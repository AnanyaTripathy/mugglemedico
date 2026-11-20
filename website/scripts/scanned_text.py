"""Text for scanned papers (no text layer), read with tesseract.

Called by extract_text.py for papers whose parser is scanned_columns; writes
data/text/<id>.json in the same parts format. Nothing here is approved
automatically: every part starts with "r": false and goes to the review page.

For every question:
- the crop is rendered from the upright page at 2x (the same render as the
  question images), the question number in the gutter is left out, and the
  render is enlarged 2x more before tesseract reads it
- every part is read twice: with its whole question, and again on its own
  as a single line; the two readings must agree for the part to be text
- each OCR line becomes one part; the stem ends at the first option marker
  and the options are split at the (1) (2) (3) (4) markers
- a line becomes a small image of itself when anything in it is not certain:
  low OCR confidence, a character outside plain text, a number that is not
  a plain whole number (decimals, minus signs, letters and digits mixed as in
  formulas, raised or lowered digits), a word not in the word list, a line
  much taller than text (a fraction, a stacked formula), or a wide gap
  inside the line (a table)
- ink taller than a few lines of text is a figure; one above the options
  becomes the figure image, one among the options keeps the full crop
- when the options cannot be found or split, the full crop is kept
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image

import crop_paper as cp
import extract_text as et
from parsers import scanned_columns as sc
from parsers.base import PageRaster, ParsedQuestion

RENDER = cp.SCALE  # pixels per point of the render that is read (2x)
ENLARGE = 2  # the render is enlarged this much before OCR
PX = RENDER * ENLARGE  # OCR pixels per point
DARK = 160  # gray below this is ink when measuring the render
GUTTER_PAD = 2  # points left of the text edge kept, so no letter is cut

LINE_CONF = 88  # mean word confidence a text line needs
WORD_CONF = 70  # lowest word confidence a text line may hold
UNKNOWN_CONF = 92  # a word not in the word list needs this confidence to stay text
TALL_LINE = 1.6  # of the size; a line taller than this is stacked (fraction, formula)
WIDE_GAP = 2.5  # of the size; a gap this wide inside a line looks like a table
FIGURE_TALL = 2.6  # of the size; ink this tall in one piece is a figure
LABEL_REACH = 1.5  # of the size; lines this close to a figure, off the text edge, are its labels
SCRIPT_RISE = 0.18  # of the size; digits sitting this far off the line are scripts
CAP_SHARE = 0.72  # cap / ascender height of the paper's font as a share of its size
MARKER_X = 4  # points; option markers start this close to the text edge
MARKER_INDENT_DEFAULT = 20  # points; option text starts this far right of its marker
MARKER_INDENT = MARKER_INDENT_DEFAULT  # set per paper by process()
MARKER_INDENT_MAX = 36  # points; and not further
MARKER_WIDTH = 16  # points; widest a marker such as (4) can be
NOISE = re.compile(r"^[—–\-|_~'‘’.,=»«]+$")
NOISE_CONF = 60

# plain text: letters, whole numbers and simple punctuation; anything else
# (brackets, signs, dashes, degree, slash, unknown symbols) is not certain
PLAIN_WORD = re.compile(r"^[(\"'‘“]?[A-Za-z]+(?:[-'’][A-Za-z]+)*[)\"'’”]?[.,;:?!]?[)\"'’”]?$")
PLAIN_NUMBER = re.compile(r"^\(?\d+\)?[.,;:]?$")
PUNCTUATION = re.compile(r"^[.,;:?!]$")  # printed with a space before it, as "yield ?"
STRICT_MARK = re.compile(r"^\(([1-4])\)$")
ASCENDERS = set("bdfhklt") | set("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
DESCENDERS = set("gjpqy,;()[]{}")
TESSERACT_ENV = sc.TESSERACT_ENV


class Word:
    __slots__ = ("text", "conf", "x0", "y0", "x1", "y1")

    def __init__(self, text, conf, x0, y0, x1, y1):
        self.text, self.conf = text, conf
        # points, relative to the crop
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1


class Line:
    def __init__(self, words: list[Word]):
        self.words = sorted(words, key=lambda w: w.x0)
        self.flags: set[str] = set()
        self.base = 0.0
        self.cap_top = 0.0

    @property
    def x0(self):
        return min(w.x0 for w in self.words)

    @property
    def x1(self):
        return max(w.x1 for w in self.words)

    @property
    def y0(self):
        return min(w.y0 for w in self.words)

    @property
    def y1(self):
        return max(w.y1 for w in self.words)


def ocr_words(image: Image.Image, psm: str = "6") -> list[tuple[tuple, Word]]:
    """tesseract words of an image with their (block, paragraph, line) key."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "q.png"
        image.save(path)
        out = subprocess.run(
            ["tesseract", str(path), "-", "--psm", psm, "tsv"],
            capture_output=True, env=TESSERACT_ENV,
        ).stdout.decode("utf-8", "replace")
    words = []
    for row in out.splitlines()[1:]:
        cells = row.split("\t")
        if len(cells) < 12 or cells[0] != "5" or not cells[11].strip():
            continue
        left, top, width, height = (int(v) for v in cells[6:10])
        word = Word(
            cells[11].strip(), float(cells[10]),
            left / PX, top / PX, (left + width) / PX, (top + height) / PX,
        )
        words.append(((cells[2], cells[3], cells[4]), word))
    return words


def build_lines(words) -> list[Line]:
    groups: dict[tuple, list[Word]] = {}
    for key, word in words:
        groups.setdefault(key, []).append(word)
    lines = [Line(ws) for ws in groups.values()]
    return sorted(lines, key=lambda l: (l.y0, l.x0))


def baseline(line: Line) -> float:
    """Bottom of the words without descenders; the line's bottom otherwise."""
    bottoms = [w.y1 for w in line.words if not set(w.text) & DESCENDERS]
    return float(np.median(bottoms)) if bottoms else line.y1


def estimate_size(lines: list[Line]) -> float | None:
    """Font size in points from the height of capitals and ascenders."""
    heights = [
        line.base - w.y0
        for line in lines
        for w in line.words
        if set(w.text) & ASCENDERS and w.conf >= 80 and PLAIN_WORD.match(w.text)
    ]
    if len(heights) < 3:
        return None
    return float(np.median(heights)) / CAP_SHARE


def figure_boxes(ink: np.ndarray, size: float) -> list[tuple[float, float, float, float]]:
    """Ink taller than a few text lines in one connected piece, in points.
    Text lines are joined sideways only a little, so they stay flat."""
    rows, cols = ink.shape
    # close small gaps sideways (letters into words) but not between lines
    reach = int(1.5 * RENDER)
    wide = ink.copy()
    for s in range(1, reach + 1):
        wide[:, s:] |= ink[:, :-s]
        wide[:, :-s] |= ink[:, s:]
    tall = int(FIGURE_TALL * size * RENDER)
    boxes = []
    seen = np.zeros_like(wide)
    # connected pieces by flood fill over columns of runs; scans are small
    ys, xs = np.nonzero(wide)
    order = np.lexsort((xs, ys))
    for idx in order:
        y, x = ys[idx], xs[idx]
        if seen[y, x]:
            continue
        stack = [(y, x)]
        seen[y, x] = True
        y0 = y1 = y
        x0 = x1 = x
        while stack:
            cy, cx = stack.pop()
            y0, y1, x0, x1 = min(y0, cy), max(y1, cy), min(x0, cx), max(x1, cx)
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < rows and 0 <= nx < cols and wide[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        if y1 - y0 >= tall:
            boxes.append((x0 / RENDER, y0 / RENDER, (x1 + 1) / RENDER, (y1 + 1) / RENDER))
    # join boxes that touch
    merged: list[list[float]] = []
    for box in sorted(boxes, key=lambda b: b[1]):
        for m in merged:
            if box[0] <= m[2] + 4 and box[2] >= m[0] - 4 and box[1] <= m[3] + 4 and box[3] >= m[1] - 4:
                m[:] = [min(m[0], box[0]), min(m[1], box[1]), max(m[2], box[2]), max(m[3], box[3])]
                break
        else:
            merged.append(list(box))
    return [tuple(m) for m in merged]


def word_flags(word: Word, line: Line, size: float, cap_top: float) -> set[str]:
    """Why a word cannot be trusted as text, if it cannot."""
    text = word.text
    if PLAIN_NUMBER.match(text):
        # a whole number; a raised or lowered digit would be read as part of it
        if word.y0 < cap_top - SCRIPT_RISE * size or word.y1 > line.base + SCRIPT_RISE * size:
            return {"script"}
        return set()
    if any(ch.isdigit() for ch in text):
        return {"formula"}  # decimals, signs, units, letters and digits mixed
    if PUNCTUATION.match(text):
        return set()
    if not PLAIN_WORD.match(text):
        return {"symbol"}
    letters = re.sub(r"[^A-Za-z'’-]", "", text)
    if len(re.sub(r"[^A-Za-z]", "", letters)) >= 3 and word.conf < UNKNOWN_CONF:
        words = vocabulary()
        parts = re.split(r"[-'’]", letters.lower())
        if not all(not p or p in words or p.rstrip("s") in words for p in parts):
            return {"unknown word"}
    return set()


_vocabulary: set[str] | None = None


def vocabulary() -> set[str]:
    """extract_text's word list plus every word of approved text parts
    (stems and options) of the papers that have a text layer."""
    global _vocabulary
    if _vocabulary is None:
        words = set(et.vocabulary())
        for file in et.TEXT_DIR.glob("*.json"):
            try:
                questions = json.loads(file.read_text(encoding="utf-8"))["questions"]
            except (OSError, ValueError, KeyError):
                continue
            for question in questions.values():
                parts = list(question.get("stem", []))
                for option in question.get("options") or []:
                    parts += option
                for part in parts:
                    if part.get("t") == "text" and part.get("r") and "ocr" not in part.get("why", []):
                        words |= {w.lower() for w in re.findall(r"[A-Za-z]{3,}", part["v"])}
        _vocabulary = words
    return _vocabulary


def judge_line(line: Line, size: float):
    """Flags for the line as a whole, and where its capitals reach."""
    if line.y1 - line.y0 > TALL_LINE * size:
        line.flags.add("stacked")
    for a, b in zip(line.words, line.words[1:]):
        if b.x0 - a.x1 > WIDE_GAP * size:
            line.flags.add("wide gap")
    caps = [line.base - w.y0 for w in line.words if set(w.text) & ASCENDERS and PLAIN_WORD.match(w.text)]
    line.cap_top = line.base - (float(np.median(caps)) if caps else CAP_SHARE * size)


def reread(big: Image.Image, words: list[Word]) -> tuple[str, list[float]]:
    """The words of one part read again on their own, as a single line."""
    pad = 1.5
    x0 = max(0, int((min(w.x0 for w in words) - pad) * PX))
    y0 = max(0, int((min(w.y0 for w in words) - pad) * PX))
    x1 = min(big.width, int((max(w.x1 for w in words) + pad) * PX))
    y1 = min(big.height, int((max(w.y1 for w in words) + pad) * PX))
    piece = big.crop((x0, y0, x1, y1))
    canvas = Image.new("L", (piece.width + 40, piece.height + 40), 255)
    canvas.paste(piece, (20, 20))
    found = [w for _, w in ocr_words(canvas, "7")]
    return " ".join(w.text for w in found), [w.conf for w in found]


def segment_flags(words: list[Word], line: Line, size: float, big: Image.Image) -> set[str]:
    """Why the words of one part cannot be trusted as text."""
    flags = set(line.flags)
    text = " ".join(w.text for w in words)
    again, again_confs = reread(big, words)
    if again != text:
        flags.add("readings differ")
        confs = [w.conf for w in words]
    else:
        # the same text twice: the better confidence of the two counts
        confs = [max(w.conf, c) for w, c in zip(words, again_confs)]
        for word, conf in zip(words, confs):
            word.conf = conf
    if np.mean(confs) < LINE_CONF or min(confs) < WORD_CONF:
        flags.add("low confidence")
    for word in words:
        flags |= word_flags(word, line, size, line.cap_top)
    return flags


class ScanPartWriter(et.PartWriter):
    """Line images from the upright scan, with the paper made transparent."""

    def crop(self, page: int, box: pymupdf.Rect, name: str, transparent: bool):
        matrix = pymupdf.Matrix(et.SCALE, et.SCALE)
        pix = self.raster.doc[page].get_pixmap(matrix=matrix, clip=box, alpha=False)
        image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        if transparent:
            # light speckle of the scan is paper, not ink
            alpha = image.convert("L").point(lambda v: 0 if v >= 225 else min(255, int((225 - v) * 1.4)))
            image = Image.new("RGBA", image.size, (0, 0, 0, 255))
            image.putalpha(alpha)
        self.dir.mkdir(parents=True, exist_ok=True)
        target = self.dir / f"q{self.number}-{name}.webp"
        image.save(target, "WEBP", lossless=True, method=6)
        return f"{self.url}/{target.name}", image.width, image.height


def marker_digit(big: Image.Image, word: Word) -> int | None:
    """An option marker read again on its own as "(n)", digits only.
    Several versions vote, as for the question numbers."""
    pad = 1.0
    box = (
        max(0, int((word.x0 - pad) * PX)), max(0, int((word.y0 - pad) * PX)),
        min(big.width, int((word.x1 + pad) * PX)), min(big.height, int((word.y1 + pad) * PX)),
    )
    piece = big.crop(box).point(lambda v: 0 if v < 160 else 255)
    canvas = Image.new("L", (piece.width + 40, piece.height + 40), 255)
    canvas.paste(piece, (20, 20))
    votes = Counter()
    with tempfile.TemporaryDirectory() as tmp:
        for k, (image, psm) in enumerate([(canvas, "8"), (canvas, "7"), (canvas.resize((canvas.width // 2, canvas.height // 2)), "8")]):
            path = Path(tmp) / f"m{k}.png"
            image.save(path)
            out = subprocess.run(
                ["tesseract", str(path), "-", "--psm", psm, "-c", "tessedit_char_whitelist=()1234"],
                capture_output=True, env=TESSERACT_ENV,
            ).stdout.decode("utf-8", "replace")
            digits = re.sub(r"\D", "", out)
            if len(digits) == 1:
                votes[int(digits)] += 1
    if votes:
        (value, count), *rest = votes.most_common()
        if count >= 2 and (not rest or rest[0][1] < count):
            return value
    return None


def marker_shaped(line: Line, text_x: float) -> bool:
    """Does the line start like an option: a short word at the text edge with
    the text indented well past it?"""
    words = line.words
    first = words[0]
    # the first real word after it; dashes and bars of noise do not count
    after = next((w for w in words[1:] if not (NOISE.match(w.text) and w.conf < NOISE_CONF)), None)
    return (
        after is not None
        and abs(first.x0 - text_x) <= MARKER_X
        and len(first.text) <= 5
        and first.x1 - first.x0 <= MARKER_WIDTH
        and MARKER_INDENT <= after.x0 - first.x0 <= MARKER_INDENT_MAX
    )


def find_markers(lines: list[Line], text_x: float, big: Image.Image):
    """Option markers as (line index, word index, option number 1-4), or None.

    A marker is found by its place: a short first word at the text edge with
    the rest of the line indented well past it (or a clean "(n)" later on a
    line that has one). Each is read again as digits; the last four must
    read 1, 2, 3, 4 in order, with no reading against it and at least two
    confirmed."""
    candidates = []
    for li, line in enumerate(lines):
        words = line.words
        first = words[0]
        if marker_shaped(line, text_x):
            candidates.append((li, 0, first))
            for wi, word in enumerate(words[1:], start=1):
                if STRICT_MARK.match(word.text) and wi + 1 < len(words):
                    candidates.append((li, wi, word))
    if len(candidates) < 4:
        return None
    chosen = candidates[-4:]
    marks, confirmed = [], 0
    for n, (li, wi, word) in enumerate(chosen, start=1):
        strict = STRICT_MARK.match(word.text.rstrip(".,"))
        digit = int(strict.group(1)) if strict else marker_digit(big, word)
        if digit is not None and digit != n:
            return None  # read as another option number
        confirmed += digit == n
        marks.append((li, wi, n))
    if confirmed < 2:
        return None
    return marks


def drop_marker_noise(lines: list[Line], marks):
    """Dashes and bars tesseract makes of the gap after an option marker."""
    for li, wi, _ in marks:
        line = lines[li]
        if wi + 1 >= len(line.words):
            continue
        marker = line.words[wi]
        keep = line.words[: wi + 1]
        rest = line.words[wi + 1 :]
        while len(rest) > 1 and NOISE.match(rest[0].text) and rest[0].conf < NOISE_CONF and rest[0].x0 < marker.x0 + MARKER_INDENT:
            rest = rest[1:]
        line.words = keep + rest


def part_box(page: int, origin: tuple[float, float], words: list[Word], line: Line, size: float, next_x=None):
    ox, oy = origin
    x0 = min(w.x0 for w in words) - 0.8
    x1 = max(w.x1 for w in words) + 0.8
    if next_x is not None:
        x1 = min(x1, next_x - 0.5)
    top = min([line.base - 0.8 * size] + [w.y0 - 0.5 for w in words])
    bottom = max([line.base + 0.28 * size] + [w.y1 + 0.5 for w in words])
    return pymupdf.Rect(ox + x0, oy + top, ox + x1, oy + bottom)


def make_part(writer, page, origin, line: Line, start, end, size, name, next_x=None, split=False):
    words = line.words[start:end]
    text = " ".join(w.text for w in words)
    flags = segment_flags(words, line, size, writer.big)
    box = part_box(page, origin, words, line, size, next_x)
    record = [page, *(round(v, 2) for v in box)]
    why = sorted(flags | {"ocr"} | ({"split"} if split else set()))
    if flags:
        src, w, h = writer.crop(page, box, name, transparent=True)
        return {
            "t": "img", "src": src, "w": w, "h": h,
            "em": round(box.height / size, 3),
            "drop": round((box.y1 - (origin[1] + line.base)) / size, 3),
            "r": False, "why": why, "box": record,
        }
    return {"t": "text", "v": text, "r": False, "why": why, "box": record}


def figure_band(lines: list[Line], ink: np.ndarray, fy0: float, fy1: float, size: float, height: float):
    """The figure as all ink between the text line above it and the one below,
    with its labels. Returns (the other lines, (x0, y0, x1, y1) in points)."""
    labels: list[Line] = []
    band = None
    for _ in range(4):
        before = (fy0, fy1, len(labels))
        for l in lines:
            if l not in labels and l.y1 > fy0 and l.y0 < fy1:
                labels.append(l)
        # captions and labels just above or below it ("10 V", "Circuit 1",
        # "R  Q") do not start at the text edge or hold no real word, unlike
        # text and option lines
        grown = True
        while grown:
            grown = False
            for l in lines:
                wordy = any(re.search(r"[A-Za-z]{3,}", w.text) and w.conf >= 80 for w in l.words)
                if l in labels or marker_shaped(l, GUTTER_PAD) or (l.x0 <= GUTTER_PAD + MARKER_X and wordy):
                    continue
                if fy1 <= l.y0 < fy1 + LABEL_REACH * size or fy0 - LABEL_REACH * size < l.y1 <= fy0:
                    labels.append(l)
                    fy0, fy1 = min(fy0, l.y0), max(fy1, l.y1)
                    grown = True
        rest = [l for l in lines if l not in labels]
        top = max([l.y1 for l in rest if l.y1 <= fy0] + [0.0])
        bottom = min([l.y0 for l in rest if l.y0 >= fy1] + [height])
        y0 = int(top * RENDER) + 1
        ys, xs = np.nonzero(ink[y0 : int(bottom * RENDER) - 1])
        if not len(ys):
            break
        # one point of margin, never into the text lines around it
        band = (
            xs.min() / RENDER - 1, max(top, (y0 + ys.min()) / RENDER - 1),
            (xs.max() + 1) / RENDER + 1, min(bottom, (y0 + ys.max() + 1) / RENDER + 1),
        )
        fy0, fy1 = min(fy0, band[1]), max(fy1, band[3])
        if (fy0, fy1, len(labels)) == before:
            break
    return [l for l in lines if l not in labels], band


def extract_question(doc, raster: PageRaster, paper_id: str, question: ParsedQuestion, size_hint: float | None):
    if len(question.pieces) != 1:
        return {"status": "image", "why": "question split over columns"}, None
    piece = question.pieces[0]
    page = piece.page
    area = pymupdf.Rect(piece.text_left - GUTTER_PAD, piece.rect.y0, piece.rect.x1, piece.rect.y1)
    x0, y0, x1, y1 = raster.px_box(page, area)
    render = raster.rgb(page).crop((x0, y0, x1, y1)).convert("L")
    origin = (x0 / RENDER, y0 / RENDER)
    big = render.resize((render.width * ENLARGE, render.height * ENLARGE), Image.LANCZOS)
    lines = build_lines(ocr_words(big))
    if not lines:
        return {"status": "image", "why": "no text read"}, None
    for line in lines:
        line.base = baseline(line)
    size = estimate_size(lines) or size_hint
    if size is None:
        return {"status": "image", "why": "text size not found"}, None

    # figures: tall ink in one piece; OCR lines beside them are its labels
    ink = np.asarray(render) < DARK
    figures = figure_boxes(ink, size)
    band = None
    if figures:
        lines, band = figure_band(
            lines, ink, min(f[1] for f in figures), max(f[3] for f in figures), size,
            render.height / RENDER,
        )
    if not lines:
        return {"status": "image", "why": "only a figure"}, size

    text_x = GUTTER_PAD  # the crop starts GUTTER_PAD left of the text edge
    for line in lines:
        judge_line(line, size)

    marks = find_markers(lines, text_x, big)
    if marks is None:
        return {"status": "image", "why": "options not found"}, size
    drop_marker_noise(lines, marks)
    first_line = marks[0][0]

    # a figure must sit above the options; among them the crop stays whole
    figure_part = None
    if band is not None:
        if band[3] > lines[first_line].y0 - 1:
            return {"status": "image", "why": "figure among the options"}, size
        figure_part = pymupdf.Rect(
            origin[0] + band[0], origin[1] + band[1], origin[0] + band[2], origin[1] + band[3]
        )

    writer = ScanPartWriter(raster, paper_id, question.number)
    writer.big = big
    stem = []
    for k, line in enumerate(lines[:first_line]):
        stem.append(make_part(writer, page, origin, line, 0, len(line.words), size, f"s{k}"))
    if marks[0][1] > 0:
        line = lines[first_line]
        stem.append(make_part(writer, page, origin, line, 0, marks[0][1], size, f"s{first_line}",
                              line.words[marks[0][1]].x0, split=True))
    if not stem:
        return {"status": "image", "why": "empty stem"}, size

    # option n runs from its marker to the next marker
    options: list[list[dict]] = [[] for _ in range(4)]
    bounds = marks + [(len(lines), 0, 5)]
    for (li, wi, n), (nli, nwi, _) in zip(bounds, bounds[1:]):
        k = 0
        r = li
        while r < len(lines) and (r < nli or (r == nli and nwi > 0)):
            line = lines[r]
            start = wi + 1 if r == li else 0
            end = nwi if r == nli else len(line.words)
            if start < end:
                next_x = line.words[end].x0 if end < len(line.words) else None
                # cut out of a line shared with another option
                split = start > (1 if r == li else 0) or end < len(line.words)
                options[n - 1].append(
                    make_part(writer, page, origin, line, start, end, size, f"o{n}-{k}", next_x, split)
                )
                k += 1
            r += 1
        if not options[n - 1]:
            return {"status": "image", "why": f"option {n} is empty"}, size

    # a word broken over two stem lines
    for a, b in zip(stem, stem[1:]):
        if a["t"] == "text" and b["t"] == "text" and a["v"].endswith("-") and b["v"][:1].islower():
            for part in (a, b):
                part["why"] = sorted(set(part["why"]) | {"split"})

    figure = None
    if figure_part is not None:
        src, w, h = writer.crop(page, figure_part, "fig", transparent=False)
        figure = {"src": src, "w": w, "h": h, "r": False, "box": [page, *(round(v, 2) for v in figure_part)]}

    parts = stem + [p for option in options for p in option]
    has_image = any(p["t"] == "img" for p in parts)
    return {
        "status": "figure" if figure else ("inline" if has_image else "text"),
        "tables": 0,
        "size": round(size, 2),
        "stem": stem,
        "figure": figure,
        "options": options,
        "reviewed": False,
    }, size


def process(paper_id: str, source: dict) -> int:
    global MARKER_INDENT
    # papers that set option text close to its marker ("(1) 0.60 cm")
    MARKER_INDENT = source.get("marker_indent", MARKER_INDENT_DEFAULT)
    doc, raster, result = cp.parse_paper(paper_id, source)
    if doc is None:
        print(f"{paper_id}: could not read the paper")
        return 1
    raster = PageRaster(doc, RENDER)  # the 2x upright render the crops come from
    parts_dir = et.IMAGE_DIR / paper_id / "parts"
    if parts_dir.exists():
        shutil.rmtree(parts_dir)

    questions_in = sorted((q for q in result.questions if q.pieces), key=lambda q: q.number)
    # render every page once before the threads share the raster
    for page in sorted({p.page for q in questions_in for p in q.pieces}):
        raster.rgb(page)
    vocabulary()

    with ThreadPoolExecutor(8) as pool:
        first = list(pool.map(lambda q: extract_question(doc, raster, paper_id, q, None), questions_in))
    sizes = [s for _, s in first if s]
    hint = float(np.median(sizes)) if sizes else None
    entries = {}
    for question, (entry, size) in zip(questions_in, first):
        if size is None and entry.get("why") == "text size not found" and hint:
            entry, _ = extract_question(doc, raster, paper_id, question, hint)
        entries[question.number] = entry

    target = et.TEXT_DIR / f"{paper_id}.json"
    old = cp.load_json(target, {}).get("questions", {})
    questions = {}
    for number, entry in sorted(entries.items()):
        entry = et.keep_reviews(old.get(str(number)), entry)
        questions[str(number)] = entry
    cp.write_json(target, {"id": paper_id, "questions": questions})

    counts = Counter(q["status"] for q in questions.values())
    why = Counter(q.get("why") for q in questions.values() if q["status"] == "image")
    reviewed = sum(1 for q in questions.values() if q.get("reviewed"))
    print(f"{paper_id}: {dict(counts)}; approved {reviewed} of {len(questions)}")
    if why:
        print(f"{paper_id}: kept as full image: {dict(why)}")
    return 0
