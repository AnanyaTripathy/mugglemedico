"""Layout used by the AIPMT 2000-2006 papers.

- two columns, every question starts with "Q.<n>" at the left edge of a column
- the same header and footer lines repeat on every page
- an "ANSWER KEY" table follows the last question, with alternating
  "Ques." and "Ans" rows
"""

from __future__ import annotations

import re
from collections import defaultdict

import pymupdf

from .base import Answer, PageRaster, ParsedQuestion, ParseResult, Piece

NAME = "qdot_keytable"

MARKER = re.compile(r"^Q\.(\d{1,3})$")
KEY_HEADING = re.compile(r"answer\s*key", re.I)
KEY_END = re.compile(r"hints|solutions?", re.I)

COLUMN_GAP = 40  # markers further apart than this are in different columns
MARKER_TOLERANCE = 6  # how far a marker may sit from its column's left edge
COLUMN_PAD_LEFT = 4
COLUMN_PAD_RIGHT = 6
PAGE_MARGIN_RIGHT = 24
MAX_LOOKUP = 40  # points to look above a marker for the gap between questions
MIN_GAP = 1.5  # points of blank space that separate two questions
ROW_TOLERANCE = 4  # points; words this close vertically are one table row
CELL_TOLERANCE = 10  # points; an answer belongs to the number above it
LINE_DRIFT = 6  # points a header or footer line may move between pages
HEADER_OVERLAP = 4  # points below the header searched for a blank row


def _lines(page: pymupdf.Page):
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = "".join(span["text"] for span in line["spans"]).strip()
            if text:
                yield pymupdf.Rect(line["bbox"]), text


def _find_key(doc: pymupdf.Document):
    for index, page in enumerate(doc):
        for rect, text in _lines(page):
            if KEY_HEADING.search(text):
                return index, rect.y0
    return None, None


def _repeated_lines(doc: pymupdf.Document, last_page: int):
    """Header and footer lines: same text at the same height on most pages."""
    positions = defaultdict(list)
    for index in range(last_page + 1):
        seen = {}
        for rect, text in _lines(doc[index]):
            # the first question often starts at the same height on every page
            if MARKER.match(text.split()[0]):
                continue
            seen.setdefault(re.sub(r"\d+", "#", text), rect.y0)
        for key, y0 in seen.items():
            positions[key].append(y0)
    needed = max(2, int((last_page + 1) * 0.6))
    repeated = {}
    for key, ys in positions.items():
        middle = sorted(ys)[len(ys) // 2]
        if sum(1 for y in ys if abs(y - middle) <= LINE_DRIFT) >= needed:
            repeated[key] = middle
    return repeated


def _page_limits(page: pymupdf.Page, repeated: dict[str, float]):
    """Vertical range of a page that can hold question content."""
    height = page.rect.height
    top, bottom = 0.0, height
    for rect, text in _lines(page):
        usual = repeated.get(re.sub(r"\d+", "#", text))
        if usual is None or abs(rect.y0 - usual) > LINE_DRIFT:
            continue
        if rect.y1 < height * 0.25:
            top = max(top, rect.y1)
        elif rect.y0 > height * 0.75:
            bottom = min(bottom, rect.y0)
    # a rule drawn just above the footer belongs to the footer
    for drawing in page.get_drawings():
        rect = drawing["rect"]
        if (
            rect.width > page.rect.width * 0.5
            and rect.height < 4
            and bottom - 8 <= rect.y0 <= bottom + 2
        ):
            bottom = min(bottom, rect.y0)
    return top, bottom - 1.5


def _column_lefts(markers_by_page) -> list[float]:
    xs = sorted(m[0] for markers in markers_by_page.values() for m in markers)
    if not xs:
        return []
    groups = [[xs[0]]]
    for x in xs[1:]:
        if x - groups[-1][-1] > COLUMN_GAP:
            groups.append([x])
        else:
            groups[-1].append(x)
    # a real column holds many markers; a stray "Q.5" in a sentence does not
    return [min(group) for group in groups if len(group) >= len(xs) * 0.1]


def _cut_above(rows: list[bool], raster: PageRaster, marker_y: float, floor: int):
    """Pixel row where the question starting at marker_y begins.

    The cut is placed in the blank band above the first line of the question.
    Starting from the ink of the marker line and walking up through touching
    ink keeps tall first lines (fractions, vector arrows, a bond drawn above
    the line) with their question. Hairline gaps, like the one under a dot or
    an accent, are stepped over.
    """
    start = max(floor, raster.to_px(marker_y))
    row = start
    limit = min(len(rows) - 1, row + raster.to_px(8))
    while row < limit and not rows[row]:
        row += 1
    lowest = max(floor, start - raster.to_px(MAX_LOOKUP))
    min_gap = max(2, raster.to_px(MIN_GAP))

    while True:
        while row > lowest and rows[row - 1]:
            row -= 1
        if row <= lowest:
            break
        probe = row - 1
        while probe > lowest and not rows[probe - 1] and row - probe < min_gap:
            probe -= 1
        if row - probe >= min_gap or probe <= lowest:
            return max(floor, row - 1), True
        row = probe

    if row <= floor:
        return floor, True
    return start, False


def _parse_key(doc: pymupdf.Document, key_page: int, key_y: float):
    answers: dict[int, Answer] = {}
    problems: list[str] = []
    for index in range(key_page, min(key_page + 3, len(doc))):
        page = doc[index]
        words = page.get_text("words")
        start = key_y if index == key_page else 0
        end = page.rect.height
        for rect, text in _lines(page):
            if rect.y0 > start + 2 and KEY_END.search(text) and len(text) < 40:
                end = min(end, rect.y0)
        rows = defaultdict(list)
        for x0, y0, x1, y1, text, *_ in words:
            if not (start + 2 < y0 < end):
                continue
            center = (y0 + y1) / 2
            for key in rows:
                if abs(key - center) <= ROW_TOLERANCE:
                    rows[key].append(((x0 + x1) / 2, text))
                    break
            else:
                rows[center].append(((x0 + x1) / 2, text))

        pending: list[tuple[float, int]] = []
        for _, cells in sorted(rows.items()):
            cells.sort()
            label = next((t for _, t in cells if not re.match(r"^[\d,*]", t)), "")
            values = [(x, t) for x, t in cells if re.match(r"^[\d,*]", t)]
            if label.lower().startswith("que"):
                pending = [(x, int(t)) for x, t in values if t.isdigit()]
            elif label.lower().startswith("ans") and pending:
                for x, text in values:
                    near = min(pending, key=lambda cell: abs(cell[0] - x))
                    if abs(near[0] - x) > CELL_TOLERANCE:
                        problems.append(f"answer '{text}' has no question above it")
                        continue
                    options = [int(v) for v in re.findall(r"\d", text)]
                    if not options or any(v not in (1, 2, 3, 4) for v in options):
                        answers[near[1]] = None
                        problems.append(f"Q{near[1]}: answer '{text}' is not 1-4")
                    else:
                        answers[near[1]] = options[0] if len(options) == 1 else options
                pending = []
        if end < page.rect.height:
            break
    return answers, problems


def parse(
    doc: pymupdf.Document, raster: PageRaster, options: dict | None = None
) -> ParseResult:
    result = ParseResult(questions=[], answers={})

    key_page, key_y = _find_key(doc)
    if key_page is None:
        result.errors.append("no 'ANSWER KEY' heading found")
        return result

    repeated = _repeated_lines(doc, key_page)

    markers_by_page: dict[int, list[tuple[float, float, int]]] = {}
    for index in range(key_page + 1):
        found = []
        for x0, y0, _, _, text, *_ in doc[index].get_text("words"):
            match = MARKER.match(text)
            if match and not (index == key_page and y0 >= key_y):
                found.append((x0, y0, int(match.group(1))))
        markers_by_page[index] = found

    lefts = _column_lefts(markers_by_page)
    if not lefts:
        result.errors.append("no 'Q.<n>' markers found")
        return result
    result.notes.append(
        f"columns start at x = {', '.join(f'{x:.0f}' for x in lefts)} pt"
    )

    current: ParsedQuestion | None = None
    by_number: dict[int, ParsedQuestion] = {}

    for index in range(key_page + 1):
        page = doc[index]
        top, bottom = _page_limits(page, repeated)
        if index == key_page:
            bottom = min(bottom, key_y - 2)

        column_markers: list[list[tuple[float, int]]] = [[] for _ in lefts]
        for x0, y0, number in markers_by_page[index]:
            column = min(range(len(lefts)), key=lambda i: abs(lefts[i] - x0))
            if abs(lefts[column] - x0) <= MARKER_TOLERANCE:
                column_markers[column].append((y0, number))

        # headings and rules that run across the columns sit above the questions
        first_marker = min(
            (y for markers in column_markers for y, _ in markers), default=bottom
        )
        if len(lefts) > 1:
            gutter = lefts[1] - COLUMN_PAD_RIGHT
            for rect, _ in _lines(page):
                if rect.x0 < gutter - 20 and rect.x1 > gutter + 20:
                    if top < rect.y1 <= first_marker:
                        top = rect.y1
        for drawing in page.get_drawings():
            rect = drawing["rect"]
            if (
                rect.width > page.rect.width * 0.6
                and rect.height < 4
                and top - 2 < rect.y1 <= first_marker
            ):
                top = rect.y1 + 0.3

        if bottom <= top:
            continue

        # start just below the last row of header ink
        full_rows = raster.row_ink(index, 0, page.rect.width)
        row = raster.to_px(top)
        stop = min(len(full_rows) - 1, raster.to_px(top + HEADER_OVERLAP))
        while row < stop and full_rows[row]:
            row += 1
        if full_rows[row]:
            result.warnings.append(
                f"page {index + 1}: no blank row between header and questions"
            )
        else:
            top = max(top, row / raster.scale)

        for column, left in enumerate(lefts):
            x0 = left - COLUMN_PAD_LEFT
            if column + 1 < len(lefts):
                x1 = lefts[column + 1] - COLUMN_PAD_RIGHT
            else:
                x1 = page.rect.width - PAGE_MARGIN_RIGHT
            rows = raster.row_ink(index, x0, x1)
            floor = raster.to_px(top)
            ceiling = min(len(rows), raster.to_px(bottom))

            cuts: list[tuple[int, int]] = []
            for y0, number in sorted(column_markers[column]):
                row, clean = _cut_above(rows, raster, y0, floor)
                if not clean:
                    result.warnings.append(
                        f"Q{number}: no blank gap above it on page {index + 1}"
                    )
                cuts.append((row, number))

            edges = [floor] + [row for row, _ in cuts] + [ceiling]
            owners: list[int | None] = [None] + [number for _, number in cuts]
            for position, owner in enumerate(owners):
                y_start, y_end = edges[position], edges[position + 1]
                if owner is not None:
                    if owner in by_number:
                        result.errors.append(
                            f"Q{owner} appears twice (page {index + 1})"
                        )
                    current = ParsedQuestion(owner)
                    by_number.setdefault(owner, current)
                    result.questions.append(current)
                if y_end <= y_start:
                    continue
                rect = pymupdf.Rect(
                    x0, y_start / raster.scale, x1, y_end / raster.scale
                )
                if raster.ink_box(index, rect) is None:
                    continue
                if current is None:
                    result.warnings.append(
                        f"page {index + 1}: content before the first question"
                    )
                    continue
                current.pieces.append(Piece(index, rect))

    answers, problems = _parse_key(doc, key_page, key_y)
    result.answers = answers
    result.warnings.extend(problems)
    result.notes.append(f"answer key starts on page {key_page + 1}")
    return result
