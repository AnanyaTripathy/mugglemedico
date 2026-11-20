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

Crops are cut on an upright copy of each page. A position found on the
original page only says where to look on the upright one: the rule and
every number blob are found again there and their real positions are used.
check_crops then OCRs the top and bottom of every crop: it must start with
its own number and must not reach the next one.

Options in scripts/sources.json:
    "pages"    [first, last] pages (1-based) that hold questions
    "columns"  1 or 2; with 1 only the column left of the rule is read
               (bilingual papers print the other language on the right)
    "key"      answer key spec for keys.py, or "pending" when there is none
    "checked"  {"54": "why"}: numbers OCR misread whose patch was checked by
               eye (see scripts/.cache/scanned/<pdf>/overlays); listed in the
               report, never accepted without an entry here
    "text_left" {"4:2": 334}: where the text starts (points) in column 2 of
               page 4, for a column where a tall figure or indented options
               outvote the text edge
"""

from __future__ import annotations

import math
import re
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
    "text_left": {},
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
MIN_PIECE = 8  # points; shorter leftovers of a column are dropped (one text
# line at the top of a column is at least a line pitch, about 12 pt; less is
# header residue such as the border of the language box)
MIN_LINE = 3  # points; a piece needs ink at least this tall (a line of text)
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
        lines = []  # leftmost start of each block of ink rows (one per line)
        line = None
        for y in range(self.top, self.bottom):
            x0, x1 = int(self.left(y)), int(self.right(y))
            row = self.img[y, x0:x1] < DARK
            # two dark pixels side by side, so specks do not count
            pair = row[:-1] & row[1:]
            hits = np.flatnonzero(pair)
            if len(hits):
                start = x0 + hits[0] - self.shift(y)
                starts.append(start)
                line = start if line is None else min(line, start)
            elif line is not None:
                lines.append(line)
                line = None
        if line is not None:
            lines.append(line)
        if not starts:
            return False

        def mode(values):
            bins = np.bincount((np.array(values) // 4).astype(int))
            return float(np.argmax(bins) * 4)

        self.text_left = mode(starts)
        # a column of tall figures or indented lists outvotes the text edge
        # when every pixel row counts; then one vote per line is right
        by_line = mode(lines)
        if abs(by_line - self.text_left) > NUMBER_ALIGN * PT:
            self.text_left = by_line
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
                forced = opts["text_left"].get(f"{index + 1}:{number + 1}")
                if forced is not None:
                    column.text_left = forced * PT
                    column.forced_left = column.text_left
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
        marks = []
        used = {}
        for box in column.numbers:
            number = starts.get((id(column), box[0]))
            if number is None:
                continue
            real = upright.real_box(box)
            if real is None:
                result.errors.append(
                    f"Q{number}: no number found on the upright page "
                    f"near page {column.page + 1} y {box[0] / PT:.0f} pt"
                )
                continue
            if real in used:
                result.errors.append(
                    f"Q{number} and Q{used[real]} land on the same number on the upright page"
                )
                continue
            used[real] = number
            marks.append((real[0], number))
        marks.sort()
        for y, number in marks:
            y_start = reach_up(upright, max(upright.top, y - int(START_PAD * PT)), cursor)
            if y_start < y - int(START_PAD * PT):
                result.notes.append(
                    f"Q{number} starts {(y - int(START_PAD * PT) - y_start) / PT:.0f} pt above its number "
                    "(a figure or label printed above it)"
                )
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
RULE_END_MATCH = 6  # points; the mapped rule ends must land this close
SNAP_Y = 4  # points; a number blob on the upright page this close to the mapped spot
SNAP_X = 6  # points; and this close sideways


def upright_column(doc, column: Column, angle: float, cache: dict):
    """The same column on the upright page, where the rule is straight.

    The mapping from the original page only says where to look: the rule
    and every question number are found again on the upright page and their
    real positions are used. Returns (column, problem)."""
    page = doc[column.page]
    rect = page.rect
    if column.page not in cache:
        cache[column.page] = gray_page(page)
    img = cache[column.page]
    where = f"page {column.page + 1}"

    def point(x_px, y_px):
        # show_pdf_page(rotate=-angle) turns the content by +angle here
        x, y = to_upright(x_px / PT, y_px / PT, rect, angle)
        return x * PT, y * PT

    # the original rule, mapped, must agree with the rule found upright along
    # its whole length, not only in the middle
    rule = find_rule(img)
    if rule is None:
        return None, f"{where}: no column rule on the upright page"
    a, b, top, bottom = rule
    original = find_rule(column.img)
    oa, ob, otop, obottom = original
    for y in (otop, (otop + obottom) / 2, obottom):
        mx, my = point(oa + ob * y, y)
        if abs(a + b * my - mx) > RULE_MATCH * PT:
            return None, (
                f"{where}: mapped rule at y {my / PT:.0f} pt is "
                f"{abs(a + b * my - mx) / PT:.1f} pt from the upright rule"
            )
    _, mapped_top = point(oa + ob * otop, otop)
    _, mapped_bottom = point(oa + ob * obottom, obottom)
    if abs(mapped_top - top) > RULE_END_MATCH * PT or abs(mapped_bottom - bottom) > RULE_END_MATCH * PT:
        return None, (
            f"{where}: rule ends upright y {top / PT:.0f}-{bottom / PT:.0f} pt, "
            f"mapped {mapped_top / PT:.0f}-{mapped_bottom / PT:.0f} pt"
        )

    width = img.shape[1]
    margin, clear = PAGE_MARGIN * PT, RULE_CLEAR * PT
    if column.index == 0:
        left, right = (lambda y: margin), (lambda y: a + b * y - clear)
    else:
        left, right = (lambda y: a + b * y + clear), (lambda y: width - margin)
    upright = Column(column.page, column.index, img, left, right, int(top), int(bottom), lambda y: 0)
    if not upright.find_text_left():
        return None, f"{where}: no text found on the upright page"
    if getattr(column, "forced_left", None) is not None:
        upright.text_left = column.forced_left
    upright.find_numbers()
    blobs = list(upright.numbers)

    def real_box(box):
        """The number blob on the upright page that belongs to an original
        number patch, or None."""
        y0, y1, x0, x1 = box
        mx, my = point((x0 + x1) / 2, (y0 + y1) / 2)
        near = [
            u for u in blobs
            if abs((u[0] + u[1]) / 2 - my) <= SNAP_Y * PT
            and abs((u[2] + u[3]) / 2 - mx) <= SNAP_X * PT
        ]
        if not near:
            return None
        return min(near, key=lambda u: abs((u[0] + u[1]) / 2 - my))

    upright.real_box = real_box
    return upright, None


REACH_GAP = 5  # points; blank rows between two questions are at least this many
REACH_MAX = 40  # points; furthest a question may start above its number
REACH_INDENT = 40  # points right of the text edge such ink must start (options start at ~28)
REACH_TALL = 4  # points; such ink is at least this tall (a label), not specks
REACH_INK = 80  # dark pixels at least


def reach_up(column: Column, y: int, floor: int) -> int:
    """Where a question really starts: a figure or its label may be printed
    above the number. When ink touches the rows just above y, move up through
    it (gaps smaller than REACH_GAP are inside the question) to the next
    blank gap. Never above floor (the start of the previous question)."""
    x0 = int(max(column.left(y), 0))
    x1 = int(column.right(y))
    gap = int(REACH_GAP * PT)
    limit = max(floor, y - int(REACH_MAX * PT))
    rows = (column.img[limit:y, x0:x1] < DARK).sum(axis=1) >= 2
    top = y
    blank = 0
    for k in range(len(rows) - 1, -1, -1):
        if rows[k]:
            top = limit + k
            blank = 0
        else:
            blank += 1
            if blank >= gap:
                break
    else:
        return y  # no clear gap within reach: keep the number as the start
    if top >= y:
        return y
    # a line of the previous question starts at the text edge (or at its
    # option text); a label or figure of this one starts well right of it
    block = column.img[top:y, x0:x1] < DARK
    if not label_above(block, x0, column.text_left):
        return y
    return max(limit, top - int(START_PAD * PT))


def label_above(block: np.ndarray, x0: float, text_left: float) -> bool:
    """Is this ink (rows above a number) a label or figure of the question?
    It must be as tall as text, not specks, and start well right of the text
    edge, where no line of the previous question starts."""
    if block.sum() < REACH_INK:
        return False
    runs = row_runs(block.sum(axis=1) >= 2, int(ROW_MERGE * PT))
    if not any(b - a >= REACH_TALL * PT for a, b in runs):
        return False
    cols = np.flatnonzero(block.sum(axis=0) >= 2)
    return bool(len(cols)) and x0 + cols[0] >= text_left + REACH_INDENT * PT


def add_piece(question: ParsedQuestion, column: Column, y0: int, y1: int):
    if (y1 - y0) / PT < MIN_PIECE:
        return
    # stay clear of the rule over the whole height of the piece
    x0 = max(column.left(y0), column.left(y1))
    x1 = min(column.right(y0), column.right(y1))
    region = column.img[y0:y1, int(x0) : int(x1)] < DARK
    if region.sum() < 20:
        return  # nothing printed there
    # at least one run of ink as tall as a line of text; a thin stroke left
    # from the header or a speck is not part of the question
    runs = row_runs(region.sum(axis=1) >= 2, int(ROW_MERGE * PT))
    if not any(b - a >= MIN_LINE * PT for a, b in runs):
        return
    rect = pymupdf.Rect(x0 / PT, y0 / PT, x1 / PT, y1 / PT)
    question.pieces.append(Piece(column.page, rect, text_left=column.text_left / PT))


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


CHECK_LINE = 15  # points; height of the strip read at the top and bottom of a crop
CHECK_BOTTOM = 2  # lines at the bottom of a crop searched for the next number
LEAD_NUMBER = re.compile(r"^\W{0,2}(\d{1,3})\s*[.,:]")


def render_clip(page: pymupdf.Page, box: pymupdf.Rect) -> np.ndarray:
    pix = page.get_pixmap(dpi=DPI, clip=box, colorspace=pymupdf.csGRAY, alpha=False)
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)


def ink_rows(img: np.ndarray):
    """Top and bottom row with ink, or None."""
    rows = np.flatnonzero(((img < DARK).sum(axis=1)) >= 2)
    return (int(rows[0]), int(rows[-1]) + 1) if len(rows) else None


def gutter_numbers(img: np.ndarray, gutter: int, work: Path, name: str):
    """Every number blob in the gutter strip [0, gutter) of img, read as
    digits: [(top row, value or None)]."""
    flags = ((img[:, :gutter] < DARK).sum(axis=1)) >= 2
    found = []
    for k, (y0, y1) in enumerate(row_runs(flags, int(ROW_MERGE * PT))):
        if (y1 - y0) / PT < NUMBER_MIN / 2:
            continue  # a speck
        cols = np.flatnonzero((img[y0:y1, :gutter] < DARK).sum(axis=0))
        box = (y0, y1, int(cols[0]), int(cols[-1]) + 1)
        found.append((y0, read_number(img, box, work, f"{name}-{k}")))
    return found


def first_gutter_row(img: np.ndarray, gutter: int, top: int, reach: int) -> int | None:
    """First row from top with a number-sized blob of ink in the gutter."""
    flags = ((img[top : top + reach, :gutter] < DARK).sum(axis=1)) >= 2
    for y0, y1 in row_runs(flags, int(ROW_MERGE * PT)):
        if (y1 - y0) / PT >= NUMBER_MIN:
            return top + y0
    return None


def line_text(img: np.ndarray, digits: bool = False) -> str:
    """tesseract text of one strip, as a single line; digits only if asked."""
    big = Image.fromarray(img)
    canvas = Image.new("L", (big.width + 60, big.height + 60), 255)
    canvas.paste(big, (30, 30))
    extra = ["-c", "tessedit_char_whitelist=0123456789."] if digits else []
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "line.png"
        canvas.save(path)
        out = subprocess.run(
            ["tesseract", str(path), "-", "--psm", "7", *extra],
            capture_output=True, env=TESSERACT_ENV,
        )
    return out.stdout.decode("utf-8", "replace").strip()


def strip_number(img: np.ndarray, gutter: int) -> int | None:
    """The gutter of one line read as a whole strip, digits only."""
    text = line_text(img[:, :gutter], digits=True).rstrip(".")
    return int(text) if text.isdigit() else None


def check_question(doc, question: ParsedQuestion, next_number: int | None, work: Path):
    """OCR the top and bottom of every piece of a cut question.

    The first piece must start with the question's own number; a piece that
    continues the question in the next column must not start with a number;
    no piece may hold the next question's number near its bottom.
    Returns a list of problems."""
    problems = []
    number = question.number
    for k, piece in enumerate(question.pieces):
        page = doc[piece.page]
        img = render_clip(page, piece.rect)
        span = ink_rows(img)
        if span is None:
            problems.append(f"piece {k + 1} is blank")
            continue
        top, bottom = span
        gutter = int((piece.text_left - piece.rect.x0 - GUTTER_CLEAR) * PT)
        line = int(CHECK_LINE * PT)
        name = f"q{number}-{k}"

        if k == 0:
            # a label or figure may sit above the number; anything else above
            # it (a line of the previous question) fails below
            row = first_gutter_row(img, gutter, top, int(REACH_MAX * PT))
            if row is not None and row - top > line // 3:
                above = img[top:row] < DARK
                if label_above(above, 0, gutter + GUTTER_CLEAR * PT):
                    top = max(top, row - int(START_PAD * PT))
        head = img[top : top + line]
        head_numbers = [v for y, v in gutter_numbers(head, gutter, work, name + "t") if y < line // 2]
        text = line_text(head)
        lead = LEAD_NUMBER.match(text)
        if k == 0:
            # three readings: the number blob alone, the gutter strip of the
            # first line, and the first word of the whole line; one must agree
            strip = strip_number(head, gutter)
            ok = number in head_numbers or strip == number or (lead and int(lead.group(1)) == number)
            if not ok:
                seen = head_numbers or "nothing"
                problems.append(
                    f"top does not start with {number}: gutter read {seen}, "
                    f"strip read {strip}, line reads '{text[:40]}'"
                )
        elif head_numbers:
            problems.append(
                f"continuation piece {k + 1} starts with a number: {head_numbers}, line reads '{text[:40]}'"
            )

        if next_number is None:
            continue
        tail = img[max(top + line // 2, bottom - CHECK_BOTTOM * line) : bottom]
        tail_numbers = [v for _, v in gutter_numbers(tail, gutter, work, name + "b")]
        last_line = img[max(top, bottom - line) : bottom]
        last = line_text(last_line)
        tail_lead = LEAD_NUMBER.match(last)
        if (
            next_number in tail_numbers
            or strip_number(last_line, gutter) == next_number
            or (tail_lead and int(tail_lead.group(1)) == next_number)
        ):
            problems.append(
                f"bottom of piece {k + 1} holds Q{next_number}: last line reads '{last[:40]}'"
            )
    return problems


def check_crops(doc, questions: list[ParsedQuestion]) -> dict[int, list[str]]:
    """check_question for every question, in parallel. {number: problems}."""
    ordered = sorted(questions, key=lambda q: q.number)
    following = {q.number: n.number for q, n in zip(ordered, ordered[1:])}
    work = CACHE / Path(getattr(doc, "source_name", doc.name)).stem / "check"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    with ThreadPoolExecutor(8) as pool:
        results = pool.map(
            lambda q: (q.number, check_question(doc, q, following.get(q.number), work)),
            ordered,
        )
    return {n: p for n, p in results if p}
