"""Turn the question crops into text where the text layer can be trusted.

Usage (from the website folder):
    scripts/.venv/bin/python scripts/extract_text.py 2000

For every question it reads the characters inside the question's crop box
(font, size, baseline) and splits the question into the stem, an optional
figure and the four options. Each line becomes a part on its own:

    text   plain text, with sub/superscripts written as LaTeX ($_{2}$, $^{-5}$)
    image  a small crop of that line, when anything in it is not certain
           (a fraction, a root, a vector arrow, an unknown character)

Diagrams become one figure image shown below the stem. When the question
cannot be split cleanly (options not found, options drawn inside a figure)
the whole question stays a full image, as before.

A part is approved automatically only when it is plain text: no sub or
superscript, no symbol from a symbol font, and not cut out of a longer line.
Everything else waits for scripts/review_server.py.

Scanned papers (no text layer) are read with tesseract instead; see
scanned_text.py.

Output: data/text/<id>.json and small images in public/papers/<id>/parts/.
Review decisions already in data/text/<id>.json are kept when the extracted
part is unchanged.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

import pymupdf
from PIL import Image

import crop_paper as cp
from parsers.base import PageRaster, ParsedQuestion

ROOT = cp.ROOT
TEXT_DIR = ROOT / "data" / "text"
IMAGE_DIR = cp.IMAGE_DIR

SCALE = 3.0  # line and figure crops are drawn larger, they are small
SMALL = 0.82  # chars smaller than this (of the main size) are scripts
SCRIPT_SHIFT_MIN = 0.7  # points a script must sit above/below the baseline
SCRIPT_SHIFT_MAX = 0.55  # of the main size; further away is a stacked layout
ROW_GAP = 1.0  # points; baselines this close are one row
STACK_GAP = 1.05  # of the main size; rows closer than this are stacked (a fraction)
SPACE_GAP = 0.22  # of the size; a gap this wide between letters is a space
TABLE_GAP = 2.5  # of the size; a gap this wide inside a row looks like a table
BACKGROUND_SHARE = 0.5  # images covering more than this share of the page are backgrounds
FIGURE_MIN = 18  # points; drawings at least this big in both directions are figures
FIGURE_JOIN = 8  # points; figure pieces closer than this are one figure
LABEL_REACH = 14  # points above and below a figure where text counts as its labels
LABEL_SIDE = 30  # points left and right of a figure
DECOR_PAD = 3  # points above/below a row where small drawings belong to it
COL_GAP = 1.4  # of the size; a gap this wide inside a row separates table cells
COL_ALIGN = 4  # points; cells starting this close are in the same column
COL_MERGE = 30  # points; columns closer than this are one column ("a." + "Glycosuria")
HEADER_TOKEN = 4  # characters; "a b c d" style option headers have only short cells

TEXT_FONTS = (
    "TimesNewRoman",
    "Times New Roman",
    "Times-",
    "Arial",
    "Helvetica",
    "New Century Schoolbook",
)
SYMBOL_FONTS = ("SymbolMT", "Symbol")
# Hindi text; only the English is shown as text
DROP_FONTS = ("Narad",)
# papers where no question is approved automatically
NEVER_AUTO_APPROVE = {"2016-phase-1", "2016-phase-2"}
# characters from symbol and math fonts that are safe to write as text
SYMBOL_MAP = {
    "∆": "Δ",
    "µ": "μ",
    "º": "°",
    "−": "−",
}
MATH_EXTRA = {"l": "ℓ"}  # MT-Extra: script l
ACCENTS = set("ˆ˜¯ˇ˙̂̃̄⃗")  # marks drawn over a letter
LATEX_SPECIAL = {"\\": r"\backslash ", "{": r"\{", "}": r"\}", "%": r"\%", "#": r"\#",
                 "&": r"\&", "_": r"\_", "^": r"\hat{}", "$": r"\$", "–": "-", "−": "-",
                 "~": r"\sim "}


def grow(rect: pymupdf.Rect, by: float) -> pymupdf.Rect:
    return pymupdf.Rect(rect.x0 - by, rect.y0 - by, rect.x1 + by, rect.y1 + by)


def label_area(figure: pymupdf.Rect) -> pymupdf.Rect:
    """Where text belongs to a figure: on it, and beside it on its rows."""
    return pymupdf.Rect(
        figure.x0 - LABEL_SIDE, figure.y0 - LABEL_REACH, figure.x1 + LABEL_SIDE, figure.y1 + LABEL_REACH
    )


def option_marks(source: dict) -> list[str]:
    """How the paper prints its option markers: "(1)" unless set."""
    if source.get("option_marks"):
        return source["option_marks"]
    return [f"({label})" for label in source.get("option_labels", cp.DEFAULT_LABELS)]


class Char:
    __slots__ = ("c", "x0", "x1", "y0", "y1", "base", "size", "font", "kind", "flag")

    def __init__(self, c, bbox, base, size, font):
        self.c, self.base, self.size, self.font = c, base, size, font
        self.x0, self.y0, self.x1, self.y1 = bbox
        self.kind = "text"  # text, sup, sub
        self.flag = ""  # why this char is not certain, if it is not


def read_chars(page: pymupdf.Page, rect: pymupdf.Rect, masks) -> list[Char]:
    chars = []
    for block in page.get_text("rawdict", clip=rect)["blocks"]:
        for line in block.get("lines", []):
            # a line with any Hindi span is Hindi: the Latin letters and
            # numbers set next to it belong to it, so the whole line goes
            if any(span["font"].startswith(DROP_FONTS) for span in line["spans"]):
                continue
            for span in line["spans"]:
                for raw in span["chars"]:
                    x0, y0, x1, y1 = raw["bbox"]
                    middle = pymupdf.Point((x0 + x1) / 2, (y0 + y1) / 2)
                    if not rect.contains(middle) or any(m.contains(middle) for m in masks):
                        continue
                    chars.append(
                        Char(raw["c"], (x0, y0, x1, y1), raw["origin"][1], span["size"], span["font"])
                    )
    return chars


def main_size(chars: list[Char]) -> float:
    sizes = Counter(round(c.size * 2) / 2 for c in chars if c.c.strip())
    return sizes.most_common(1)[0][0] if sizes else 10.0


# main font size of the question being read (points); set per question
BODY_SIZE = [10.0]
SMALL_SCRIPT = 0.9  # on the same baseline, text smaller than this share of it is a script
# fonts whose text in this paper reads as ordinary English; set per paper
TRUSTED_FONTS: set[str] = set()
READABLE_ASCII = 0.98  # share of characters that must be plain ASCII
READABLE_WORDS = 0.85  # share of words of 3+ letters that must be real words
READABLE_MIN_WORDS = 5  # fewer words than this: every word must be a real one
_vocabulary: set[str] | None = None


def vocabulary() -> set[str]:
    """English words: the system word list when there is one, plus every word
    already read from fonts that are trusted by name in the papers."""
    global _vocabulary
    if _vocabulary is None:
        words: set[str] = set()
        dictionary = Path("/usr/share/dict/words")
        if dictionary.exists():
            words |= {w.strip().lower() for w in dictionary.read_text(errors="ignore").split()}
        for file in TEXT_DIR.glob("*.json"):
            try:
                questions = json.loads(file.read_text(encoding="utf-8"))["questions"]
            except (OSError, ValueError, KeyError):
                continue
            for question in questions.values():
                for part in question.get("stem", []):
                    if part.get("t") == "text" and part.get("r"):
                        words |= {w.lower() for w in re.findall(r"[A-Za-z]{3,}", part["v"])}
        _vocabulary = words
    return _vocabulary


def readable_fonts(doc: pymupdf.Document, pieces) -> set[str]:
    """Fonts, not trusted by name, whose text in this paper is readable:
    almost all plain ASCII, no private-use characters, and real words."""
    spans: dict[str, list[str]] = {}
    for page_number, rect in pieces:
        for block in doc[page_number].get_text("rawdict", clip=rect)["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    font = span["font"]
                    if font.startswith(TEXT_FONTS + SYMBOL_FONTS + DROP_FONTS + ("MT-Extra",)):
                        continue
                    spans.setdefault(font, []).append("".join(c["c"] for c in span["chars"]))
    words = vocabulary()
    trusted = set()
    for font, texts in spans.items():
        text = "".join(texts)
        ink = [c for c in text if c.strip()]
        if not ink:
            continue
        if any(0xE000 <= ord(c) <= 0xF8FF or c == "\ufffd" for c in ink):
            continue
        if sum(1 for c in ink if 0x20 <= ord(c) <= 0x7E) / len(ink) < READABLE_ASCII:
            continue
        tokens = [t.lower() for t in re.findall(r"[A-Za-z]{3,}", " ".join(texts))]
        real = sum(1 for t in tokens if t in words)
        if len(tokens) >= READABLE_MIN_WORDS:
            if real / len(tokens) >= READABLE_WORDS:
                trusted.add(font)
        elif real == len(tokens):
            trusted.add(font)
    return trusted


def map_char(char: Char) -> tuple[str, str]:
    """Returns (text, reason). reason is '' for plain text, 'symbol' for a
    mapped character, or 'unsure' when the character cannot be trusted."""
    c, font = char.c, char.font
    code = ord(c) if c else 0
    if 0xE000 <= code <= 0xF8FF or c == "�":
        return c, "unsure"
    if c in ACCENTS:
        return c, "unsure"
    if font.startswith("MT-Extra"):
        return (MATH_EXTRA[c], "symbol") if c in MATH_EXTRA else (c, "unsure")
    if font.startswith(SYMBOL_FONTS):
        return SYMBOL_MAP.get(c, c), "symbol"
    if not font.startswith(TEXT_FONTS) and font not in TRUSTED_FONTS:
        return c, "unsure"
    if c in SYMBOL_MAP:
        return SYMBOL_MAP[c], "symbol"
    if code > 0x2FF and not (0x370 <= code <= 0x3FF) and c not in "–—‘’“”…×÷±≤≥≠→←↑↓°":
        return c, "unsure"
    return c, ""


class Row:
    def __init__(self, base: float):
        self.base = base
        self.chars: list[Char] = []
        self.flags: set[str] = set()
        self.decor: list[pymupdf.Rect] = []  # drawings that belong to the row
        self.last_base = base
        self.piece: pymupdf.Rect | None = None

    @property
    def x0(self):
        return min(c.x0 for c in self.chars)

    @property
    def x1(self):
        return max(c.x1 for c in self.chars)


def build_rows(chars: list[Char], size: float) -> list[Row]:
    normal = sorted((c for c in chars if c.size >= size * SMALL and c.c.strip()), key=lambda c: c.base)
    rows: list[Row] = []
    for char in normal:
        if rows and abs(char.base - rows[-1].base) <= ROW_GAP:
            rows[-1].chars.append(char)
        else:
            rows.append(Row(char.base))
            rows[-1].chars.append(char)
    for row in rows:
        row.base = Counter(round(c.base, 1) for c in row.chars).most_common(1)[0][0]

    # spaces carry no ink but tell us where words end; keep them on their row
    for char in chars:
        if not char.c.strip() and rows:
            row = min(rows, key=lambda r: abs(r.base - char.base))
            if abs(row.base - char.base) <= ROW_GAP:
                row.chars.append(char)

    # small characters are sub or superscripts of the nearest row
    for char in chars:
        if char.size >= size * SMALL or not char.c.strip() or not rows:
            continue
        row = min(rows, key=lambda r: abs(r.base - char.base))
        shift = char.base - row.base
        row.chars.append(char)
        if abs(shift) > size * SCRIPT_SHIFT_MAX:
            char.flag = "stacked script"
        elif shift <= -SCRIPT_SHIFT_MIN:
            char.kind = "sup"
        elif shift >= SCRIPT_SHIFT_MIN:
            char.kind = "sub"
        else:
            char.flag = "small text"

    # rows much closer than a normal line are one stacked layout (a fraction)
    for above, below in zip(rows, rows[1:]):
        if below.base - above.base < size * STACK_GAP:
            overlap = min(above.x1, below.x1) - max(above.x0, below.x0)
            near = overlap > -size  # side by side, not just one above another
            if near:
                above.flags.add("stacked")
                below.flags.add("stacked")
    # a stacked layout becomes one block, read and cropped together
    blocks: list[Row] = []
    for row in rows:
        if (
            blocks
            and "stacked" in row.flags
            and "stacked" in blocks[-1].flags
            and row.base - blocks[-1].last_base < size * STACK_GAP
        ):
            block = blocks[-1]
            if len([c for c in row.chars if c.c.strip()]) > len(
                [c for c in block.chars if c.c.strip() and abs(c.base - block.base) <= ROW_GAP]
            ):
                block.base = row.base
            block.chars += row.chars
            block.last_base = row.base
        else:
            row.last_base = row.base
            blocks.append(row)
    for row in blocks:
        row.chars.sort(key=lambda c: (c.x0, c.base))
    return blocks


def has_ink(raster: PageRaster, page_number: int, box: pymupdf.Rect, chars=()) -> bool:
    """Is anything visible in box apart from text? Some PDFs place blank
    images behind the text."""
    x0, y0, x1, y1 = raster.px_box(page_number, box)
    if x1 <= x0 or y1 <= y0:
        return False
    region = raster.gray(page_number).crop((x0, y0, x1, y1)).copy()
    for char in chars:
        cx0, cy0, cx1, cy1 = raster.px_box(page_number, pymupdf.Rect(char.x0, char.y0, char.x1, char.y1))
        if cx1 > x0 and cx0 < x1 and cy1 > y0 and cy0 < y1:
            region.paste(255, (max(0, cx0 - x0), max(0, cy0 - y0), min(x1 - x0, cx1 - x0), min(y1 - y0, cy1 - y0)))
    dark = region.point(lambda v: 255 if v < 200 else 0).histogram()[255]
    return dark > (x1 - x0) * (y1 - y0) * 0.004


def find_figures(page: pymupdf.Page, rect: pymupdf.Rect, size: float, raster: PageRaster, chars=()) -> tuple[list[pymupdf.Rect], list[pymupdf.Rect]]:
    """Returns (figures, small decorations) inside rect."""
    boxes = []
    for info in page.get_image_info():
        whole = pymupdf.Rect(info["bbox"])
        if whole.get_area() > BACKGROUND_SHARE * page.rect.get_area():
            continue  # a background under the text, not a picture
        box = whole & rect
        if box.width > 10 and box.height > 10 and has_ink(raster, page.number, box, chars):
            boxes.append(box)
    small = []
    for drawing in page.get_drawings():
        box = drawing["rect"]
        if not rect.intersects(box):
            continue
        if box.get_area() > BACKGROUND_SHARE * page.rect.get_area():
            continue  # a page-sized fill or frame, not a drawing
        box = box & rect
        if box.width >= FIGURE_MIN and box.height >= FIGURE_MIN:
            boxes.append(box)
        else:
            small.append(pymupdf.Rect(box))
    # many small strokes close together are a drawing too (circuits, tables)
    clusters = []
    for box in small:
        for cluster in clusters:
            if grow(cluster[0], FIGURE_JOIN).intersects(box):
                cluster[0] |= box
                cluster[1] += 1
                break
        else:
            clusters.append([pymupdf.Rect(box), 1])
    decor = []
    for box, count in clusters:
        if count >= 4 and box.width >= FIGURE_MIN and box.height >= FIGURE_MIN:
            boxes.append(box)
        else:
            decor.append(box)
    # join figure pieces
    figures: list[pymupdf.Rect] = []
    for box in sorted(boxes, key=lambda b: b.y0):
        for i, fig in enumerate(figures):
            if grow(fig, FIGURE_JOIN).intersects(box):
                figures[i] = fig | box
                break
        else:
            figures.append(pymupdf.Rect(box))
    return figures, [d for d in decor if not any(f.contains(d) for f in figures)]


def row_text(chars: list[Char]) -> tuple[str, set[str]]:
    """Text of a run of characters, sub/superscripts as LaTeX. Returns the text
    and the reasons it is not plain (script, symbol, unsure ...)."""
    reasons: set[str] = set()
    out: list[str] = []
    script_kind, script = None, []
    previous = None
    italic = False

    def flush():
        nonlocal script_kind, script
        if script_kind:
            body = "".join(script).strip()
            if body:
                out.append(f"${'^' if script_kind == 'sup' else '_'}{{{body}}}$")
            script_kind, script = None, []

    for char in chars:
        text, why = map_char(char)
        if why:
            reasons.add(why)
        if char.flag:
            reasons.add("unsure")
        if char.kind == "text" and char.c.strip() and char.size < SMALL_SCRIPT * BODY_SIZE[0]:
            # smaller than the line but on its baseline: a superscript or a
            # subscript, and there is no telling which
            reasons.add("small script")
        if previous is not None and char.c.strip() and previous.c.strip():
            gap = char.x0 - previous.x1
            if gap > SPACE_GAP * max(char.size, previous.size):
                if char.kind == "text":
                    flush()
                    out.append(" ")
            if gap > TABLE_GAP * max(char.size, previous.size):
                reasons.add("wide gap")
        if char.kind in ("sup", "sub"):
            reasons.add("script")
            if script_kind and script_kind != char.kind:
                flush()
            script_kind = char.kind
            body = LATEX_SPECIAL.get(text, text)
            if re.fullmatch(r"[A-Za-z]+", text):
                body = rf"\mathrm{{{text}}}"
            script.append(body)
        else:
            flush()
            slanted = "Italic" in char.font and char.c.strip() != ""
            if slanted != italic and char.c.strip():
                out.append("*")  # italic on or off
                italic = slanted
            out.append({"$": "\\$", "*": "\\*"}.get(text, text))
        previous = char
    flush()
    if italic:
        out.append("*")
    joined = re.sub(r" {2,}", " ", "".join(out)).strip()
    joined = re.sub(r" \*$", "*", joined).replace("* *", " ")
    return joined, reasons


def split_options(rows: list[Row], marks: list[str]):
    """Find the option markers. Returns (stem segments, option segments) where
    a segment is (row, first char index, last char index + 1), or None."""
    found = []  # (row index, char index, option number)
    for r, row in enumerate(rows):
        squeezed = []
        for i, char in enumerate(row.chars):
            if char.c.strip():
                squeezed.append((i, char.c))
        text = "".join(c for _, c in squeezed)
        for number, mark in enumerate(marks):
            for match in re.finditer(re.escape(mark), text):
                index = squeezed[match.start()][0]
                if mark.endswith(")") and not mark.startswith("("):
                    # "1)" style: only at the start of the line
                    if match.start() != 0:
                        continue
                elif not mark.startswith("("):
                    before = row.chars[index - 1].c if index > 0 else " "
                    if before.strip():
                        continue
                found.append((r, index, number))
    found.sort()
    numbers = [n for _, _, n in found]
    cut = None
    if numbers[:4] == [0, 1, 2, 3] and len(numbers) > 4 and numbers[4] == 0:
        # English options come first; markers that start again are the Hindi
        # copy, whose text was dropped. Everything from there on is ignored.
        cut = (found[4][0], found[4][1])
        found = found[:4]
        numbers = numbers[:4]
    if numbers != [0, 1, 2, 3]:
        return None

    first_row, first_char, _ = found[0]
    stem = [(r, 0, len(rows[r].chars)) for r in range(first_row)]
    if first_char > 0:
        stem.append((first_row, 0, first_char))

    options: list[list] = [[] for _ in marks]
    starts = {}  # option number -> x where its text starts
    marks_by_row: dict[int, list] = {}
    for r, i, n in found:
        marks_by_row.setdefault(r, []).append((i, n))
    current = None
    for r in range(first_row, len(rows)):
        row = rows[r]
        row_end = len(row.chars)
        if cut is not None:
            if r > cut[0] or (r == cut[0] and cut[1] == 0):
                break
            if r == cut[0]:
                row_end = cut[1]
        if r in marks_by_row:
            spots = sorted(marks_by_row[r])
            for k, (i, n) in enumerate(spots):
                end = spots[k + 1][0] if k + 1 < len(spots) else row_end
                options[n].append((r, i, end))
                starts[n] = row.chars[i].x0
                current = n
        elif current is not None:
            # a line without a marker continues the option in its column
            x = row.x0
            candidates = [n for n, start in starts.items() if start <= x + 2]
            # the latest option that starts in this column owns the line
            owner = max(candidates, key=lambda n: (round(starts[n]), n)) if candidates else current
            options[owner].append((r, 0, row_end))
    return stem, options


def has_mark(row: Row, marks: list[str]) -> bool:
    """Does the row hold an option marker? Such rows are never figure labels."""
    ink = [(i, c.c) for i, c in enumerate(row.chars) if c.c.strip()]
    text = "".join(c for _, c in ink)
    for mark in marks:
        for match in re.finditer(re.escape(mark), text):
            index = ink[match.start()][0]
            if mark.endswith(")") and not mark.startswith("("):
                if match.start() == 0:
                    return True
            elif mark.startswith("(") or index == 0 or not row.chars[index - 1].c.strip():
                return True
    return False


def cells_of(row: Row, size: float, start: int = 0, end: int | None = None):
    """Split a row (or part of it) where the gap between letters is wide.
    Returns (first index, end index) pairs over row.chars."""
    end = len(row.chars) if end is None else end
    cells, begin, last = [], None, None
    for i in range(start, end):
        char = row.chars[i]
        if not char.c.strip():
            continue
        if begin is None:
            begin = i
        elif char.x0 - row.chars[last].x1 > COL_GAP * size:
            cells.append((begin, last + 1))
            begin = i
        last = i
    if begin is not None:
        cells.append((begin, last + 1))
    return cells


def is_header_row(row: Row, size: float) -> bool:
    """A row like "a  b  c  d" or "A  B  C  D" above match-the-column options."""
    cells = cells_of(row, size)
    if len(cells) < 3:
        return False
    texts = ["".join(c.c for c in row.chars[a:b] if c.c.strip()) for a, b in cells]
    return all(0 < len(t) <= HEADER_TOKEN for t in texts)


def find_table_blocks(rows: list[Row], stem_rows: list[int], size: float):
    """Runs of stem rows that look like a table: cells split by wide gaps, or
    "Column I / Column II" headers. Returns lists of row indexes."""
    blocks, current, columns = [], [], []
    for r in stem_rows:
        cells = cells_of(rows[r], size)
        starts = [rows[r].chars[a].x0 for a, _ in cells]
        multi = len(cells) >= 2
        text = "".join(c.c for c in rows[r].chars)
        header = bool(re.search(r"\b(Column|List)\s*[-–]?\s*(I|1|A)\b", text)) and multi
        spans = [(rows[r].chars[a].x0, rows[r].chars[b - 1].x1) for a, b in cells]
        joins = False
        if current:
            left = min(x0 for x0, _ in columns)
            if multi:
                joins = True
            elif any(x0 - COL_ALIGN <= starts[0] <= x1 for x0, x1 in columns if x0 > left + COL_ALIGN):
                joins = True  # a wrapped line that starts inside a later column
        if joins:
            current.append(r)
            columns += spans
        elif multi or header:
            if current:
                blocks.append(current)
            current, columns = [r], list(spans)
        else:
            if current:
                blocks.append(current)
            current, columns = [], []
    if current:
        blocks.append(current)
    return [b for b in blocks if sum(1 for r in b if len(cells_of(rows[r], size)) >= 2) >= 2]


def split_at_columns(row: Row, cells, columns: list[float], size: float):
    """Split a cell where a word starts exactly at a later column. Returns the
    new cells, or None when a cell crosses a column in the middle of a word."""
    out = []
    for a, b in cells:
        pieces = [(a, b)]
        for start in columns:
            first, last = pieces[-1]
            if not (row.chars[first].x0 + COL_ALIGN < start < row.chars[last - 1].x1):
                continue
            cut = None
            for j in range(first + 1, last):
                char, before = row.chars[j], row.chars[j - 1]
                at_word = not before.c.strip() or char.x0 - before.x1 > SPACE_GAP * size
                if char.c.strip() and at_word and abs(char.x0 - start) <= COL_ALIGN + 2:
                    cut = j
                    break
            if cut is None:
                return None
            end = cut
            while end > first and not row.chars[end - 1].c.strip():
                end -= 1
            pieces[-1] = (first, end)
            pieces.append((cut, last))
        out += pieces
    return out


def build_table(rows: list[Row], block: list[int], size: float):
    """Rebuild a table from its rows. Returns (cells, reasons) or (None, why)."""
    pieces = []  # (row index, x, first, end)
    for r in block:
        for a, b in cells_of(rows[r], size):
            pieces.append((r, rows[r].chars[a].x0, a, b))
    xs = sorted(x for _, x, _, _ in pieces)
    clusters = [[xs[0]]]
    for x in xs[1:]:
        if x - clusters[-1][-1] <= COL_ALIGN:
            clusters[-1].append(x)
        else:
            clusters.append([x])
    starts = [min(c) for c in clusters]
    columns = [starts[0]]
    for x in starts[1:]:
        if x - columns[-1] >= COL_MERGE:
            columns.append(x)
    if len(columns) < 2:
        return None, "one column"
    left = min(x for _, x, _, _ in pieces)
    table: list[list[str]] = []
    reasons: set[str] = set()
    for r in block:
        row = rows[r]
        if row.flags or row.decor:
            return None, "unsure line in table"
        cells = split_at_columns(row, cells_of(row, size), columns, size)
        if cells is None:
            return None, "cell across columns"
        new_row = not table or row.chars[cells[0][0]].x0 <= left + COL_ALIGN
        if new_row:
            table.append([""] * len(columns))
        for a, b in cells:
            x = row.chars[a].x0
            column = max(i for i, start in enumerate(columns) if start <= x + COL_ALIGN)
            # a cell that runs into the next column is not certain
            if column + 1 < len(columns) and row.chars[b - 1].x1 > columns[column + 1] - 2:
                return None, "cell across columns"
            text, why = row_text(row.chars[a:b])
            if why & {"unsure", "wide gap"}:
                return None, "unsure text in table"
            reasons |= why
            cell = table[-1][column]
            table[-1][column] = f"{cell} {text}".strip()
    if len(table) < 2:
        return None, "one row"
    return table, reasons


def option_areas(rows, pages, option_segments, marks, size):
    """The area of each option, from after its marker to the next option.
    Returns [(page, rect)] or None when the options cannot be told apart."""
    starts = []  # (page, row, marker x, text x)
    for n, segments in enumerate(option_segments):
        r, s, e = segments[0]
        row = rows[r]
        first = next((i for i in range(s, e) if row.chars[i].c.strip()), None)
        seen, after = "", None
        for i in range(s, e):
            if row.chars[i].c.strip():
                seen += row.chars[i].c
            if seen == marks[n]:
                after = row.chars[i].x1 + 1
                break
        if first is None or after is None or row.piece is None:
            return None
        starts.append((pages[r], row, row.chars[first].x0, after))
    areas = []
    for n, (page, row, mark_x, x0) in enumerate(starts):
        to_the_right = [o for o in starts if o[1] is row and o[2] > mark_x]
        x1 = min(o[2] for o in to_the_right) - 1 if to_the_right else row.piece.x1
        below = [o for o in starts if o[0] == page and o[1].base > row.base + 2]
        y1 = min(o[1].base for o in below) - 0.85 * size if below else row.piece.y1
        areas.append((page, pymupdf.Rect(x0, row.base - 0.9 * size, x1, y1)))
    return areas


class PartWriter:
    def __init__(self, raster: PageRaster, paper_id: str, number: int):
        self.raster = raster
        self.dir = IMAGE_DIR / paper_id / "parts"
        self.url = f"/papers/{paper_id}/parts"
        self.number = number

    def crop(self, page: int, box: pymupdf.Rect, name: str, transparent: bool):
        matrix = pymupdf.Matrix(SCALE, SCALE)
        pix = self.raster.doc[page].get_pixmap(matrix=matrix, clip=box, alpha=False)
        image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        if transparent:
            gray = image.convert("L")
            # keep the ink as black with matching opacity, so it can be inverted
            alpha = gray.point(lambda v: 0 if v > 245 else 255 - v)
            image = Image.new("RGBA", image.size, (0, 0, 0, 0))
            image.putalpha(alpha)
            black = Image.new("RGBA", image.size, (0, 0, 0, 255))
            black.putalpha(alpha)
            image = black
        self.dir.mkdir(parents=True, exist_ok=True)
        target = self.dir / f"q{self.number}-{name}.webp"
        image.save(target, "WEBP", lossless=True, method=6)
        return f"{self.url}/{target.name}", image.width, image.height


def segment_box(row: Row, start: int, end: int, size: float, next_start: float | None) -> pymupdf.Rect:
    chars = [c for c in row.chars[start:end] if c.c.strip()]
    x0 = min(c.x0 for c in chars)
    x1 = max(c.x1 for c in chars) if next_start is None else min(max(c.x1 for c in chars), next_start - 0.5)
    top = min([row.base - 0.8 * size] + [c.y0 for c in chars])
    bottom = max([row.base + 0.28 * size] + [c.y1 for c in chars])
    box = pymupdf.Rect(x0 - 0.8, top, x1 + 0.8, bottom)
    for decor in row.decor:
        if decor.x1 > box.x0 and decor.x0 < box.x1:
            box |= decor
    return box


def make_part(writer, page, row, start, end, size, name, next_start, extra_flags=()):
    chars = row.chars[start:end]
    text, reasons = row_text(chars)
    reasons |= set(extra_flags)
    seg_chars = [c for c in chars if c.c.strip()]
    for decor in row.decor:
        if seg_chars and decor.x1 > min(c.x0 for c in seg_chars) - 1 and decor.x0 < max(c.x1 for c in seg_chars) + 1:
            reasons.add("drawing over the line")
    if row.flags:
        reasons |= {"unsure"}
    box = segment_box(row, start, end, size, next_start)
    record = [page, *(round(v, 2) for v in box)]
    if reasons & {"unsure", "wide gap", "drawing over the line"}:
        src, w, h = writer.crop(page, box, name, transparent=True)
        base_px = (row.base - box.y0) * SCALE
        return {
            "t": "img",
            "src": src,
            "w": w,
            "h": h,
            "em": round(box.height / size, 3),
            "drop": round((box.y1 - row.base) / size, 3),
            "r": False,
            "why": sorted(reasons),
            "box": record,
        }
    plain = not (reasons & {"script", "symbol", "split", "small script"})
    return {"t": "text", "v": text, "r": plain, "why": sorted(reasons), "box": record}


def extract_question(doc, raster, paper_id, question: ParsedQuestion, marks):
    rows_all: list[tuple[int, Row]] = []
    figures_all: list[tuple[int, pymupdf.Rect]] = []
    size = None
    for piece in question.pieces:
        page = doc[piece.page]
        chars = read_chars(page, piece.rect, piece.masks)
        if not chars:
            continue
        if size is None:
            size = main_size(chars)
        figures, decor = find_figures(page, piece.rect, size, raster, chars)
        rows = []
        for row in build_rows(chars, size):
            ink = [c for c in row.chars if c.c.strip()]
            inside = [
                c
                for c in ink
                if any(
                    label_area(f).contains(pymupdf.Point((c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2))
                    for f in figures
                )
            ]
            if ink and len(inside) == len(ink) and not has_mark(row, marks):
                # a row made only of labels belongs to the figure
                for i, f in enumerate(figures):
                    if any(label_area(f).contains(pymupdf.Point(c.x0, c.y0)) for c in ink):
                        figures[i] = f | pymupdf.Rect(
                            min(c.x0 for c in ink), min(c.y0 for c in ink),
                            max(c.x1 for c in ink), max(c.y1 for c in ink),
                        )
                        break
                continue
            if inside:
                row.flags.add("figure over the line")
            rows.append(row)
        for row in rows:
            for d in decor:
                if row.base - 1.1 * size - DECOR_PAD < d.y0 and d.y1 < row.base + 0.4 * size + DECOR_PAD:
                    if d.x1 > row.x0 - 1 and d.x0 < row.x1 + 1:
                        row.decor.append(d)
        for row in rows:
            row.piece = piece.rect
        rows_all += [(piece.page, row) for row in rows]
        figures_all += [(piece.page, f) for f in figures]

    if size is None or not rows_all:
        return {"status": "image", "why": "no text layer"}
    BODY_SIZE[0] = size

    rows = [row for _, row in rows_all]
    pages = [page for page, _ in rows_all]
    # the question number at the start of the first row is not content
    first = rows[0]
    number_text = "".join(c.c for c in first.chars[:8]).replace(" ", "")
    match = re.match(r"\*?(?:Q\.?\d{1,3}\.?|\d{1,3}\.)", number_text)
    if match:
        consumed, count = 0, 0
        for i, char in enumerate(first.chars):
            if char.c.strip():
                count += 1
            if count == len(match.group(0)):
                consumed = i + 1
                break
        first.chars = first.chars[consumed:]
        while first.chars and not first.chars[0].c.strip():
            first.chars.pop(0)
        if not any(c.c.strip() for c in first.chars):
            # the number was alone on its line
            rows_all = rows_all[1:]
            rows, pages = rows[1:], pages[1:]
            if not rows:
                return {"status": "image", "why": "no text layer"}

    split = split_options(rows, marks)
    if split is None:
        return {"status": "image", "why": "options not found"}
    stem_segments, option_segments = split

    writer = PartWriter(raster, paper_id, question.number)

    # pictures among the options belong to the option they sit in; each such
    # option becomes one image of its area
    first_row = option_segments[0][0][0]
    option_figures = [
        (page, fig)
        for page, fig in figures_all
        if page > pages[first_row]
        or (page == pages[first_row] and fig.y1 > rows[first_row].base - size)
    ]
    option_boxes = None
    if option_figures:
        option_boxes = option_areas(rows, pages, option_segments, marks, size)
        if option_boxes is None:
            return {"status": "image", "why": "figure among the options"}
        for page, fig in option_figures:
            middle = pymupdf.Point((fig.x0 + fig.x1) / 2, (fig.y0 + fig.y1) / 2)
            owners = [n for n, (p, box) in enumerate(option_boxes) if p == page and box.contains(middle)]
            if len(owners) != 1:
                return {"status": "image", "why": "figure among the options"}
            p, box = option_boxes[owners[0]]
            option_boxes[owners[0]] = (p, box | fig)
        figures_all = [f for f in figures_all if f not in option_figures]

    def next_mark_x(row_index, end):
        row = rows[row_index]
        return row.chars[end].x0 if end < len(row.chars) else None

    stem = []
    whole_rows = [r for r, s, e in stem_segments if s == 0 and e == len(rows[r].chars)]
    header_row = None
    if whole_rows and whole_rows[-1] == stem_segments[-1][0] and is_header_row(rows[whole_rows[-1]], size):
        header_row = whole_rows[-1]
    blocks = find_table_blocks(rows, [r for r in whole_rows if r != header_row], size)
    in_block = {r: block for block in blocks for r in block}
    done = set()
    tables = 0
    for k, (r, s, e) in enumerate(stem_segments):
        if r in done or not any(c.c.strip() for c in rows[r].chars[s:e]):
            continue
        if r == header_row:
            cells = cells_of(rows[r], size)
            texts = [row_text(rows[r].chars[a:b])[0] for a, b in cells]
            stem.append({"t": "table", "rows": [texts], "grid": True, "header": True,
                         "r": False, "why": ["table"], "box": [pages[r], *(round(v, 2) for v in segment_box(rows[r], 0, len(rows[r].chars), size, None))]})
            tables += 1
            continue
        if r in in_block:
            block = in_block[r]
            done.update(block)
            box = segment_box(rows[block[0]], 0, len(rows[block[0]].chars), size, None)
            for other in block[1:]:
                box |= segment_box(rows[other], 0, len(rows[other].chars), size, None)
            table, why = build_table(rows, block, size)
            tables += 1
            record = [pages[r], *(round(v, 2) for v in box)]
            if table is None:
                src, w, h = writer.crop(pages[r], grow(box, 1), f"t{k}", transparent=True)
                stem.append({"t": "img", "src": src, "w": w, "h": h, "em": round(box.height / size, 3),
                             "drop": 0.0, "block": True, "r": False, "why": ["table", why], "box": record})
            else:
                header = bool(re.search(r"\b(Column|List)", " ".join(table[0])))
                stem.append({"t": "table", "rows": table, "header": header, "grid": False,
                             "r": False, "why": ["table"] + sorted(why), "box": record})
            continue
        part = make_part(writer, pages[r], rows[r], s, e, size, f"s{k}", next_mark_x(r, e) if e < len(rows[r].chars) else None,
                         ("split",) if e < len(rows[r].chars) else ())
        stem.append(part)

    if not stem:
        return {"status": "image", "why": "empty stem"}

    options = []
    for n, segments in enumerate(option_segments):
        if option_boxes is not None:
            page, box = option_boxes[n]
            box = grow(box, 1)
            src, w, h = writer.crop(page, box, f"o{n + 1}", transparent=False)
            r0 = rows[segments[0][0]]
            options.append([{
                "t": "img", "src": src, "w": w, "h": h,
                "em": round(box.height / size, 3),
                "drop": round(max(0.0, box.y1 - r0.base) / size, 3),
                "invert": False, "r": False, "why": ["picture in the option"],
                "box": [page, *(round(v, 2) for v in box)],
            }])
            continue
        parts = []
        for k, (r, s, e) in enumerate(segments):
            row = rows[r]
            chars = row.chars[s:e]
            # drop the "(1)" marker itself
            seen, cut = "", 0
            for i, char in enumerate(chars):
                if char.c.strip():
                    seen += char.c
                if seen == marks[n]:
                    cut = i + 1
                    break
            if cut:
                s += cut
                while s < e and not row.chars[s].c.strip():
                    s += 1
            if s >= e or not any(c.c.strip() for c in row.chars[s:e]):
                continue
            if header_row is not None and len(segments) == 1:
                cells = cells_of(row, size, s, e)
                if len(cells) == len(cells_of(rows[header_row], size)):
                    texts, why = zip(*(row_text(row.chars[a:b]) for a, b in cells))
                    if not set().union(*why) & {"unsure", "wide gap"}:
                        parts.append({"t": "table", "rows": [list(texts)], "grid": True, "header": False,
                                      "r": False, "why": ["table"],
                                      "box": [pages[r], *(round(v, 2) for v in segment_box(row, s, e, size, next_mark_x(r, e)))]})
                        continue
            parts.append(make_part(writer, pages[r], row, s, e, size, f"o{n + 1}-{k}", next_mark_x(r, e)))
        if not parts:
            return {"status": "image", "why": f"option {n + 1} is empty"}
        options.append(parts)

    # hyphenated word across two stem lines
    for a, b in zip(stem, stem[1:]):
        if a["t"] == "text" and b["t"] == "text" and a["v"].endswith("-") and b["v"][:1].islower():
            for part in (a, b):
                part["r"] = False
                part["why"] = sorted(set(part["why"]) | {"split"})

    figure = None
    if figures_all:
        page, box = figures_all[0]
        for other_page, other in figures_all[1:]:
            if other_page == page:
                box |= other
        box = grow(box, 2)
        # never reach into the text lines kept above or below the figure
        for row_page, row in rows_all:
            if row_page != page or row.x1 < box.x0 or row.x0 > box.x1:
                continue
            top = row.base - 0.8 * size
            bottom = row.base + 0.3 * size
            if bottom <= box.y0 + 6 or row.base < box.y0 + 2:
                box.y0 = max(box.y0, bottom)
            elif top >= box.y1 - 6 or row.base > box.y1:
                box.y1 = min(box.y1, top)
        src, w, h = writer.crop(page, box, "fig", transparent=False)
        figure = {"src": src, "w": w, "h": h, "r": False, "box": [page, *(round(v, 2) for v in box)]}

    parts = stem + [p for option in options for p in option]
    has_image = any(p["t"] == "img" for p in parts)
    status = "figure" if figure else ("inline" if has_image else "text")
    reviewed = all(p["r"] for p in parts) and (figure is None)
    return {
        "status": status,
        "tables": tables,
        "size": size,
        "stem": stem,
        "figure": figure,
        "options": options,
        "reviewed": reviewed,
    }


def keep_reviews(old: dict | None, new: dict) -> dict:
    """Carry over review decisions for parts that did not change."""
    if old and old.get("manual"):
        return old  # a question changed by hand in the review page is kept as it is
    if not old or old.get("status") == "image" or new.get("status") == "image":
        return new

    def same(a, b):
        return (
            a.get("t") == b.get("t")
            and a.get("v") == b.get("v")
            and a.get("box") == b.get("box")
            # a new reason for review cancels an approval from an earlier run
            and sorted(a.get("why", [])) == sorted(b.get("why", []))
        )

    for key in ("stem",):
        for a, b in zip(old.get(key, []), new.get(key, [])):
            if same(a, b) and a.get("r"):
                b["r"] = True
    for old_opt, new_opt in zip(old.get("options") or [], new.get("options") or []):
        for a, b in zip(old_opt, new_opt):
            if same(a, b) and a.get("r"):
                b["r"] = True
    if old.get("figure") and new.get("figure") and old["figure"].get("box") == new["figure"].get("box"):
        new["figure"]["r"] = old["figure"].get("r", False)
    parts = new["stem"] + [p for option in new["options"] for p in option]
    new["reviewed"] = all(p["r"] for p in parts) and (not new["figure"] or new["figure"]["r"])
    return new


def process(paper_id: str) -> int:
    sources = cp.load_json(cp.SCRIPTS / "sources.json", {})
    source = sources[paper_id]
    if source["parser"] == cp.scanned_columns.NAME:
        # no text layer: read with tesseract, nothing approved automatically
        import scanned_text

        return scanned_text.process(paper_id, source)
    doc, raster, result = cp.parse_paper(paper_id, source)
    if doc is None:
        print(f"{paper_id}: could not read the paper")
        return 1
    marks = option_marks(source)
    drop_lines = set(source.get("drop_lines", []))
    other_marks = source.get("other_option_marks")
    raster = PageRaster(doc, SCALE)
    TRUSTED_FONTS.clear()
    TRUSTED_FONTS.update(
        readable_fonts(doc, [(piece.page, piece.rect) for q in result.questions for piece in q.pieces])
    )
    if TRUSTED_FONTS:
        print(f"{paper_id}: fonts trusted by their text: {sorted(TRUSTED_FONTS)}")

    parts_dir = IMAGE_DIR / paper_id / "parts"
    if parts_dir.exists():
        shutil.rmtree(parts_dir)

    target = TEXT_DIR / f"{paper_id}.json"
    old = cp.load_json(target, {}).get("questions", {})
    questions = {}
    for question in sorted(result.questions, key=lambda q: q.number):
        if not question.pieces:
            continue
        question_marks = marks
        if other_marks:
            # papers that label options (1)-(4) in some subjects and (a)-(d)
            # in others: use the set this question prints
            squeezed = re.sub(r"\s+", "", cp.question_text(doc, question))
            if not all(m.replace(" ", "") in squeezed for m in marks) and all(
                m.replace(" ", "") in squeezed for m in other_marks
            ):
                question_marks = other_marks
        entry = extract_question(doc, raster, paper_id, question, question_marks)
        if drop_lines and entry.get("stem"):
            # labels the publisher prints before the options ("Options:")
            entry["stem"] = [
                part
                for part in entry["stem"]
                if not (part["t"] == "text" and part["v"].strip() in drop_lines)
            ]
        entry = keep_reviews(old.get(str(question.number)), entry)
        if paper_id in NEVER_AUTO_APPROVE and not entry.get("manual") and entry.get("status") != "image":
            # bilingual papers: every question goes to review
            for part in entry["stem"] + [x for option in entry["options"] for x in option]:
                part["r"] = False
            if entry.get("figure"):
                entry["figure"]["r"] = False
            entry["reviewed"] = False
        questions[str(question.number)] = entry

    cp.write_json(target, {"id": paper_id, "questions": questions})
    counts = Counter(q["status"] for q in questions.values())
    reviewed = sum(1 for q in questions.values() if q.get("reviewed"))
    print(f"{paper_id}: {dict(counts)}; approved {reviewed} of {len(questions)}")
    return 0


def main() -> int:
    pymupdf.TOOLS.mupdf_display_errors(False)
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("papers", nargs="+")
    args = parser.parse_args()
    return max(process(paper_id) for paper_id in args.papers)


if __name__ == "__main__":
    sys.exit(main())
