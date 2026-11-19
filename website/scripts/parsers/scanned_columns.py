"""Layout for scanned papers with no text layer (NEET 2019, NEET 2020).

- one or two columns split by a vertical rule; the rule may lean a little
  because the page was scanned at a slight angle
- each question starts with its number in a narrow strip (the gutter) left
  of the question text
- the header sits above the top of the rule and the footer below its end

Question numbers are found from the ink in the gutter; tesseract reads only
those small patches as digits. The numbers must then fit the order 1..N:
a patch tesseract could not read (or misread) is accepted only when it sits
between two read numbers and exactly fills the gap. Everything else is an
error. No text from the question itself is read here.

Options in scripts/sources.json:
    "pages"    [first, last] pages (1-based) that hold questions
    "columns"  1 or 2; with 1 only the column left of the rule is read
               (bilingual papers print the other language on the right)
    "key"      answer key spec for keys.py, or "pending" when there is none
    "checked"  {"54": "why"}: numbers OCR misread whose patch was checked by
               eye (see scripts/.cache/scanned/<pdf>/overlays); listed in the
               report, never accepted without an entry here
"""

from __future__ import annotations

import math
import os
import shutil
from collections import Counter
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image, ImageDraw, ImageFilter

from . import keys
from .base import PageRaster, ParsedQuestion, ParseResult, Piece

NAME = "scanned_columns"

DEFAULTS = {
    "pages": None,
    "columns": 1,
    "key": None,
    "checked": {},
}

DPI = 300
PT = DPI / 72  # pixels per point
DARK = 150  # gray value below which a pixel counts as ink for finding things
RULE_DARK = 180
BAND = 40  # points; height of the strips used to find the rule
RULE_MIN_FILL = 0.8  # part of a strip the rule must cover
PAGE_MARGIN = 3  # points ignored at the left and right paper edge
RULE_CLEAR = 2.5  # points kept clear of the rule on each side
GUTTER_CLEAR = 3  # points between the gutter and the question text
NUMBER_MIN = 4  # points; shortest ink a question number can be
NUMBER_MAX = 16  # points; taller is not a number (a figure, a structure)
ROW_MERGE = 1.2  # points; gaps this small inside a number are closed
START_PAD = 2.5  # points above a number that still belong to its question
MIN_PIECE = 4  # points; shorter leftovers of a column are dropped
ABOVE_RULE = 12  # points above the rule's top a first line may start
BELOW_RULE = 15  # points below the rule's end a last line may reach
PAGE_NUMBER_REACH = 30  # points above the rule searched for the page number
OCR_ZOOM = 3
NUMBER_ALIGN = 3  # points; numbers start this close to their usual place
# one thread per tesseract run: faster when several run at once, and the
# same patch always gives the same reading
TESSERACT_ENV = {**os.environ, "OMP_THREAD_LIMIT": "1"}
CACHE = Path(__file__).resolve().parent.parent / ".cache" / "scanned"


def gray_page(page: pymupdf.Page) -> np.ndarray:
    pix = page.get_pixmap(dpi=DPI, colorspace=pymupdf.csGRAY, alpha=False)
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)


def find_rule(img: np.ndarray):
    """The vertical rule between the columns as x = a + b * y (pixels), with
    the rows where it starts and ends; None when the page has no rule."""
    height, width = img.shape
    lo, hi = int(width * 0.4), int(width * 0.6)
    dark = img[:, lo:hi] < RULE_DARK
    step = int(BAND * PT)
    points = []
    for top in range(0, height - step, step):
        counts = dark[top : top + step].sum(axis=0)
        # the rule leans, so let it spread over a few pixels
        spread = np.maximum.reduce([np.roll(counts, s) for s in range(-3, 4)])
        x = int(np.argmax(spread))
        if spread[x] >= step * RULE_MIN_FILL:
            # centre of the dark columns around the best one
            near = np.arange(max(0, x - 6), min(len(counts), x + 7))
            weights = counts[near].astype(float)
            centre = float((near * weights).sum() / max(1, weights.sum()))
            points.append((top + step / 2, lo + centre))
    if len(points) < 4:
        return None
    ys = np.array([p[0] for p in points])
    xs = np.array([p[1] for p in points])
    for _ in range(3):
        b, a = np.polyfit(ys, xs, 1)
        keep = np.abs(xs - (a + b * ys)) < 4
        if keep.all():
            break
        ys, xs = ys[keep], xs[keep]
        if len(ys) < 4:
            return None

    # follow the line to find where it starts and ends
    rows = []
    for y in range(height):
        x = int(round(a + b * y))
        if 3 <= x < width - 3 and (img[y, x - 3 : x + 4] < RULE_DARK).any():
            rows.append(y)
    best, start, last = (0, 0), None, None
    for y in rows:
        if start is None or y - last > int(3 * PT):
            start = y
        last = y
        if last - start > best[1] - best[0]:
            best = (start, last)
    top, bottom = best
    # the first line of a page may start a little above the rule; the page
    # number, printed right above the rule, is the end of the header
    header = None
    window = int(15 * PT)
    for y in range(top - 1, max(0, top - int(PAGE_NUMBER_REACH * PT)), -1):
        x = int(round(a + b * y))
        if (img[y, max(0, x - window) : x + window] < DARK).sum() >= 2:
            header = y
            break
    start = top - int(ABOVE_RULE * PT)
    if header is not None:
        start = max(start, header + int(2 * PT))
    return a, b, max(0, start), min(height - 1, bottom + int(BELOW_RULE * PT))


def row_runs(flags: np.ndarray, merge: int):
    """Start and end of runs of True, closing gaps up to merge rows."""
    runs = []
    start = last = None
    for y in np.flatnonzero(flags):
        if start is None:
            start = last = y
        elif y - last > merge + 1:
            runs.append((start, last + 1))
            start = y
        last = y
    if start is not None:
        runs.append((start, last + 1))
    return runs


class Column:
    """One column of one page, in pixels of the DPI render."""

    def __init__(self, page, index, img, left, right, top, bottom, shift):
        self.page = page
        self.index = index
        self.img = img
        self.left = left  # function of y
        self.right = right  # function of y
        self.top = top
        self.bottom = bottom
        self.shift = shift  # x offset of the scan lean at row y
        self.text_left = None
        self.numbers = []  # (y0, y1, x0, x1) of each number patch

    def find_text_left(self):
        """Most lines start at the text edge; numbers sit left of it."""
        starts = []
        for y in range(self.top, self.bottom):
            x0, x1 = int(self.left(y)), int(self.right(y))
            row = self.img[y, x0:x1] < DARK
            # two dark pixels side by side, so specks do not count
            pair = row[:-1] & row[1:]
            hits = np.flatnonzero(pair)
            if len(hits):
                starts.append(x0 + hits[0] - self.shift(y))
        if not starts:
            return False
        bins = np.bincount((np.array(starts) // 4).astype(int))
        self.text_left = float(np.argmax(bins) * 4)
        return True

    def find_numbers(self):
        clear = int(GUTTER_CLEAR * PT)
        flags = np.zeros(self.img.shape[0], dtype=bool)
        for y in range(self.top, self.bottom):
            x0 = int(self.left(y))
            x1 = int(self.text_left + self.shift(y)) - clear
            if x1 > x0:
                row = self.img[y, x0:x1] < DARK
                flags[y] = (row[:-1] & row[1:]).sum() >= 1
        for y0, y1 in row_runs(flags, int(ROW_MERGE * PT)):
            height = (y1 - y0) / PT
            if not NUMBER_MIN <= height <= NUMBER_MAX:
                continue
            mid = (y0 + y1) // 2
            x0 = int(self.left(mid))
            x1 = int(self.text_left + self.shift(mid)) - clear
            patch = self.img[y0:y1, x0:x1] < DARK
            # ink in side-by-side columns; small specks of dust do not count
            counts = patch.sum(axis=0)
            runs = [
                (a, b)
                for a, b in row_runs(counts > 0, 1)
                if b - a >= 5 or counts[a:b].sum() >= 25
            ]
            if not runs:
                continue
            cols = [runs[0][0], runs[-1][1] - 1]
            # the question (text or a figure) must start on the same line
            t0 = int(self.text_left + self.shift(mid)) - clear
            t1 = int(self.right(mid))
            if not (self.img[y0:y1, t0:t1] < DARK).any():
                continue
            self.numbers.append((y0, y1, x0 + cols[0], x0 + cols[-1] + 1))


def read_number(img: np.ndarray, box, work: Path, name: str) -> int | None:
    """Read one number patch with tesseract, digits only.

    The patch is read in five slightly different versions (thinner strokes,
    smaller); a number counts only when at least two of them agree and no
    other reading has as many votes."""
    y0, y1, x0, x1 = box
    patch = Image.fromarray(img[max(0, y0 - 4) : y1 + 4, max(0, x0 - 4) : x1 + 4])
    patch = patch.resize((patch.width * OCR_ZOOM, patch.height * OCR_ZOOM), Image.LANCZOS)
    patch = patch.point(lambda v: 0 if v < 160 else 255)
    canvas = Image.new("L", (patch.width + 80, patch.height + 80), 255)
    canvas.paste(patch, (40, 40))
    canvas.save(work / f"{name}.png")
    thin3 = canvas.filter(ImageFilter.MaxFilter(3))
    thin5 = canvas.filter(ImageFilter.MaxFilter(5))
    small = thin3.resize((canvas.width // 2, canvas.height // 2))
    versions = [(thin3, "7"), (thin3, "8"), (thin5, "7"), (thin5, "8"), (small, "7")]
    votes = Counter()
    for k, (image, psm) in enumerate(versions):
        path = work / f"{name}-{k}.png"
        image.save(path)
        out = subprocess.run(
            [
                "tesseract", str(path), "-", "--psm", psm,
                "-c", "tessedit_char_whitelist=0123456789.()",
            ],
            capture_output=True,
            env=TESSERACT_ENV,
        ).stdout.decode("utf-8", "replace")
        path.unlink()
        text = out.strip()
        if "(" in text or ")" in text:
            continue  # an option label such as (1)
        digits = text.rstrip(".")
        if digits.isdigit():
            votes[int(digits)] += 1
    if votes:
        (value, count), *rest = votes.most_common()
        if count >= 2 and (not rest or rest[0][1] < count):
            return value
    return None


def ocr_text(image: Image.Image) -> str:
    """Plain tesseract text of an image; used only for checks, never stored."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "crop.png"
        image.save(path)
        out = subprocess.run(
            ["tesseract", str(path), "-", "--psm", "6"],
            capture_output=True,
            env=TESSERACT_ENV,
        )
    return out.stdout.decode("utf-8", "replace")


def align(values: list[int | None], total: int):
    """Place every number patch in the order 1..total.

    Anchors are the longest chain of readings that rise with the page
    order; the patches between two anchors must exactly fill the numbers
    between them, otherwise that stretch is reported.
    Returns (assigned number per patch or None, problems)."""
    n = len(values)
    # virtual anchors before the first and after the last patch
    points = [(-1, 0)] + [(i, v) for i, v in enumerate(values) if v and 1 <= v <= total]
    points.append((n, total + 1))
    best = [0] * len(points)
    back = [-1] * len(points)
    for j in range(1, len(points)):
        best[j] = -1
        for i in range(j):
            if best[i] < 0:
                continue
            (pi, vi), (pj, vj) = points[i], points[j]
            if pj > pi and vj > vi:
                if best[i] + 1 > best[j]:
                    best[j], back[j] = best[i] + 1, i
    chain = []
    j = len(points) - 1
    while j >= 0:
        chain.append(points[j])
        j = back[j]
    chain.reverse()

    assigned: list[int | None] = [None] * n
    problems = []
    for (pi, vi), (pj, vj) in zip(chain, chain[1:]):
        if pi >= 0:
            assigned[pi] = vi
        between = list(range(pi + 1, pj))
        need = vj - vi - 1
        if need == len(between):
            for k, index in enumerate(between):
                assigned[index] = vi + 1 + k
        else:
            problems.append((vi, vj, between))
    return assigned, problems


def prepare(doc: pymupdf.Document, options: dict) -> pymupdf.Document:
    """A copy of the paper with every page turned upright, using the lean of
    its column rule. The page content is rotated in the PDF, not redrawn, so
    the crops keep the quality of the scan. Pages without a rule are kept."""
    upright = pymupdf.open()
    angles = {}
    for index, page in enumerate(doc):
        target = upright.new_page(width=page.rect.width, height=page.rect.height)
        rule = find_rule(gray_page(page))
        angles[index] = math.degrees(math.atan(rule[1])) if rule else 0.0
        target.show_pdf_page(target.rect, doc, index, rotate=-angles[index])
    # numbers are found on the original pages, crops cut from the upright ones
    upright.original = doc
    upright.angles = angles
    upright.source_name = doc.name
    return upright


def to_upright(x: float, y: float, rect: pymupdf.Rect, angle: float):
    """A point of the original page (points) on its upright copy: turned by
    the angle around the centre, then shrunk to fit the page like
    show_pdf_page does."""
    turn = math.radians(angle)
    cos, sin = math.cos(turn), math.sin(turn)
    cx, cy = rect.width / 2, rect.height / 2
    dx, dy = x - cx, y - cy
    rx, ry = dx * cos - dy * sin, dx * sin + dy * cos
    box_w = rect.width * abs(cos) + rect.height * abs(sin)
    box_h = rect.width * abs(sin) + rect.height * abs(cos)
    fit = min(rect.width / box_w, rect.height / box_h)
    return cx + fit * rx, cy + fit * ry


def parse(doc: pymupdf.Document, raster: PageRaster, options: dict) -> ParseResult:
    opts = {**DEFAULTS, **(options or {})}
    result = ParseResult(questions=[], answers={})
    total = opts.get("total")
    first, last = opts["pages"] or [1, len(doc)]
    pages = list(range(first - 1, min(last, len(doc))))

    source = getattr(doc, "original", doc)
    angles = getattr(doc, "angles", {})
    columns: list[Column] = []
    for index in pages:
        img = gray_page(source[index])
        height, width = img.shape
        rule = find_rule(img)
        if rule is None:
            result.errors.append(f"page {index + 1}: no column rule found")
            continue
        a, b, top, bottom = rule
        mid_y = (top + bottom) / 2

        def at(y, a=a, b=b):
            return a + b * y

        def shift(y, b=b, mid_y=mid_y):
            return b * (y - mid_y)

        margin, clear = PAGE_MARGIN * PT, RULE_CLEAR * PT
        result.notes.append(
            f"page {index + 1}: rule x {at(top) / PT:.0f}-{at(bottom) / PT:.0f} pt, "
            f"y {top / PT:.0f}-{bottom / PT:.0f} pt"
        )
        sides = [
            (lambda y: margin, lambda y, at=at: at(y) - clear),
            (lambda y, at=at: at(y) + clear, lambda y: width - margin),
        ][: opts["columns"]]
        for number, (left, right) in enumerate(sides):
            column = Column(index, number, img, left, right, top, bottom, shift)
            if column.find_text_left():
                column.find_numbers()
            columns.append(column)

    # question numbers all start at the same place left of the text; option
    # labels or parts of a figure that reach into the gutter do not
    offsets = [
        (box[2] - (c.text_left + c.shift((box[0] + box[1]) // 2))) / PT
        for c in columns
        for box in c.numbers
    ]
    if offsets:
        usual = float(np.median(offsets))
        dropped = []
        for c in columns:
            keep = []
            for box in c.numbers:
                offset = (box[2] - (c.text_left + c.shift((box[0] + box[1]) // 2))) / PT
                if abs(offset - usual) <= NUMBER_ALIGN:
                    keep.append(box)
                else:
                    dropped.append(f"p{c.page + 1} y{box[0] / PT:.0f}")
            c.numbers = keep
        result.notes.append(
            f"numbers start {-usual:.1f} pt left of the text; "
            f"ignored elsewhere in the gutter: {', '.join(dropped) or 'none'}"
        )

    # read every number patch
    boxes = [(c, box) for c in columns for box in c.numbers]
    name = Path(getattr(doc, "source_name", doc.name)).stem
    work = CACHE / name / "ocr"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    with ThreadPoolExecutor(8) as pool:
        values = list(
            pool.map(
                lambda item: read_number(item[1][0].img, item[1][1], work, f"n{item[0]}"),
                enumerate(boxes),
            )
        )

    assigned, problems = align(values, total)
    for before, after, between in problems:
        where = ", ".join(
            f"p{boxes[i][0].page + 1} y{boxes[i][1][0] / PT:.0f} read {values[i]}"
            for i in between
        )
        result.errors.append(
            f"numbers between Q{before} and Q{after} do not fit: "
            f"{len(between)} patch(es) for {after - before - 1} number(s) [{where}]"
        )

    filled, misread, edge, checked = [], [], [], []
    for i, number in enumerate(assigned):
        if number is None or values[i] == number:
            continue
        reading = values[i]
        prev_read = any(values[k] == assigned[k] for k in range(i)) if i else False
        next_read = any(values[k] == assigned[k] for k in range(i + 1, len(values)))
        entry = f"Q{number}" + (f" (read as {reading})" if reading is not None else "")
        if prev_read and next_read and reading is None:
            filled.append(entry)
        elif prev_read and next_read and str(number) in opts["checked"]:
            checked.append(f"{entry}: {opts['checked'][str(number)]}")
        elif prev_read and next_read:
            misread.append(entry)
        elif str(number) in opts["checked"]:
            checked.append(f"{entry}: {opts['checked'][str(number)]}")
        else:
            edge.append(entry)
    read_ok = sum(1 for i, n in enumerate(assigned) if n is not None and values[i] == n)
    result.notes.append(f"number patches: {len(boxes)}, read by OCR: {read_ok}")
    result.notes.append(
        "not read, filled in between two read numbers: "
        + (", ".join(filled) or "none")
    )
    result.notes.append(
        "misread by OCR, checked by eye: " + ("; ".join(checked) or "none")
    )
    if misread:
        # OCR read a different number here; never accepted without a look
        result.errors.append(
            "OCR read a different number than the place it sits in: " + ", ".join(misread)
        )
    if edge:
        # before the first or after the last read number: not allowed
        result.errors.append("numbers not read at the start or end: " + ", ".join(edge))

    # cut questions on the upright pages: from one number to the next,
    # across columns and pages
    starts = {}
    for (column, box), number in zip(boxes, assigned):
        if number is not None:
            starts[(id(column), box[0])] = number
    upright_pages = {}
    current = None
    for column in columns:
        upright, problem = upright_column(doc, column, angles.get(column.page, 0.0), upright_pages)
        if problem:
            result.errors.append(problem)
            continue
        cursor = upright.top
        marks = sorted(
            (upright.map_y(box), starts[(id(column), box[0])])
            for box in column.numbers
            if (id(column), box[0]) in starts
        )
        for y, number in marks:
            y_start = max(upright.top, y - int(START_PAD * PT))
            if current is not None:
                add_piece(current, upright, cursor, y_start)
            current = ParsedQuestion(number)
            result.questions.append(current)
            cursor = y_start
        if current is not None:
            add_piece(current, upright, cursor, upright.bottom)

    write_overlays(CACHE / name / "overlays", columns, boxes, values, assigned)

    spec = opts["key"]
    if spec == "pending":
        result.notes.append("answer key: pending, no answers")
    elif spec:
        answers, key_problems = keys.read(spec, doc)
        result.answers.update(answers)
        result.errors.extend(key_problems)
    return result


RULE_MATCH = 2  # points; the mapped rule must land this close to the upright one


def upright_column(doc, column: Column, angle: float, cache: dict):
    """The same column on the upright page, where the rule is straight.
    Returns (column, problem)."""
    page = doc[column.page]
    rect = page.rect
    if column.page not in cache:
        cache[column.page] = gray_page(page)
    img = cache[column.page]

    def point(x_px, y_px):
        x, y = to_upright(x_px / PT, y_px / PT, rect, -angle)
        return x * PT, y * PT

    # the original rule, mapped, must agree with the rule found upright
    rule = find_rule(img)
    rule_x = (column.right if column.index == 0 else column.left)
    side = -1 if column.index == 0 else 1
    mid = (column.top + column.bottom) // 2
    mapped_x, _ = point(rule_x(mid) - side * RULE_CLEAR * PT, mid)
    if rule is None or abs(rule[0] + rule[1] * mid - mapped_x) > RULE_MATCH * PT:
        return None, f"page {column.page + 1}: upright page does not match the original"
    x_rule = mapped_x
    _, top = point(column.right(column.top) if column.index == 0 else column.left(column.top), column.top)
    _, bottom = point(column.right(column.bottom) if column.index == 0 else column.left(column.bottom), column.bottom)
    width = img.shape[1]
    margin, clear = PAGE_MARGIN * PT, RULE_CLEAR * PT
    if column.index == 0:
        left, right = (lambda y: margin), (lambda y: x_rule - clear)
    else:
        left, right = (lambda y: x_rule + clear), (lambda y: width - margin)
    upright = Column(column.page, column.index, img, left, right, int(top), int(bottom), lambda y: 0)

    def map_y(box):
        y0, _, x0, x1 = box
        return int(min(point(x0, y0)[1], point(x1, y0)[1]))

    upright.map_y = map_y
    return upright, None


def add_piece(question: ParsedQuestion, column: Column, y0: int, y1: int):
    if (y1 - y0) / PT < MIN_PIECE:
        return
    # stay clear of the rule over the whole height of the piece
    x0 = max(column.left(y0), column.left(y1))
    x1 = min(column.right(y0), column.right(y1))
    if (column.img[y0:y1, int(x0) : int(x1)] < DARK).sum() < 20:
        return  # nothing printed there
    rect = pymupdf.Rect(x0 / PT, y0 / PT, x1 / PT, y1 / PT)
    question.pieces.append(Piece(column.page, rect))


def write_overlays(out: Path, columns, boxes, values, assigned):
    """Page pictures with every number patch marked, for checking by eye.
    Green: read by OCR. Orange: filled in. Red: not placed."""
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    by_page = {}
    for (column, box), value, number in zip(boxes, values, assigned):
        by_page.setdefault(column.page, []).append((column, box, value, number))
    for column in columns:
        by_page.setdefault(column.page, [])
    for page, items in by_page.items():
        img = next(c.img for c in columns if c.page == page)
        picture = Image.fromarray(img).convert("RGB")
        draw = ImageDraw.Draw(picture)
        for column in [c for c in columns if c.page == page]:
            for y in (column.top, column.bottom):
                draw.line([(column.left(y), y), (column.right(y), y)], fill="blue", width=3)
            draw.line(
                [(column.right(column.top), column.top), (column.right(column.bottom), column.bottom)],
                fill="blue", width=3,
            )
        for column, (y0, y1, x0, x1), value, number in items:
            colour = "red" if number is None else ("green" if value == number else "orange")
            draw.rectangle([x0 - 4, y0 - 4, x1 + 4, y1 + 4], outline=colour, width=4)
            draw.text((x1 + 8, y0), f"{number}/{value}", fill=colour)
        picture.thumbnail((1200, 1700))
        picture.save(out / f"p{page + 1:02d}.png")
