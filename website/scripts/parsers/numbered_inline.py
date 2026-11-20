"""Layout used by the 2007-2018 papers.

- questions start with a number ("17." or "Q.17") at the left edge of a
  column; one or two columns
- most papers print the answer and solution right under each question; the
  question ends at the first "Ans." / "Sol." line and the answer is read from
  the text that follows it, so solutions never reach a crop
- a few papers have no inline answers and use a key instead (see keys.py)

Everything that differs between papers is set in the paper's "options" in
scripts/sources.json; see DEFAULTS below.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict

import pymupdf

from . import keys
from .base import Answer, PageRaster, ParsedQuestion, ParseResult, Piece

NAME = "numbered_inline"

DEFAULTS = {
    # first group is the question number
    "marker": r"^(\d{1,3})\.(?:\s|$)",
    # a line that ends the question; None when the paper has no inline answers
    "end": r"^(?:Ans(?:wer)?\b\.{0,2}|Sol\b[.:]?)(?:\s|$|\(|\[)",
    # tried in order on the text after the end line; group 1 is the option
    # tried in order on the text after the end line; {opt} is replaced by a
    # group that matches "2", "2,3", "3 or 4", "1 and 3", "2 & 3", "1*"
    "answer": [
        r"Ans(?:wer)?\.{0,2}\s*(?:will\s+be\s*)?:?\s*[\[(]\s*{opt}\s*[\])]",
        r"^Sol\b\s*[.:]?\s*[\[(]\s*{opt}\s*[\])]",
    ],
    # words that mean the question has no valid answer
    "no_answer": r"\bBonus\b|No\s+answer|All\s+answers?\s+(?:are\s+)?incorrect",
    # first and last page (1-based) that hold questions; None for all pages
    "pages": None,
    # part of the page width to read, as fractions (0.5 = left half only)
    "region": [0.0, 1.0],
    # numbering starts again at 1 for each subject
    "restart": False,
    # separate answer key, see keys.py
    "key": None,
    # points from the column edge an answer line may start
    "end_indent": 60,
    # points at the top of every page that belong to the header, when the
    # header is a picture and cannot be found from text
    "header": 0,
    # number of text columns when it cannot be found from the numbers alone;
    # None to find it
    "columns": None,
    # points; lines this close are one printed row (a question number set
    # lower than the text beside it)
    "row_tolerance": 3,
}

COLUMN_GAP = 40
MARKER_TOLERANCE = 12
END_INDENT = 60  # an answer line starts this close to the column edge
MIN_GAP = 1.5  # points of blank space between two lines
MAX_LIFT = 30  # points a line's ink may reach above its box
ROW_TOLERANCE = 3  # points; lines this close are on one printed row
TEXT_INDENT = 40  # question and option text starts this close to the edge
CAP_HEIGHT = 0.75  # of the font size, above the baseline
DESCENT = 0.25  # of the font size, below the baseline
LIFT_LIMIT = 24  # points above the first line still counted as part of it
COLUMN_PAD_LEFT = 4
COLUMN_PAD_RIGHT = 6
PAGE_MARGIN_RIGHT = 24
REGION_MARGIN = 4
LINE_DRIFT = 6
HEADER_OVERLAP = 4
SKIP_AHEAD = 3  # numbers that may be skipped before a marker is rejected
MIN_SECTION = 10  # questions before numbering may restart
SOLUTION_CHARS = 1500  # how much text after the end line is kept for the answer
LETTERS = {"a": 1, "b": 2, "c": 3, "d": 4}


def _lines(page: pymupdf.Page, x_min: float, x_max: float):
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = "".join(span["text"] for span in line["spans"]).strip()
            rect = pymupdf.Rect(line["bbox"])
            if text and x_min <= rect.x0 < x_max:
                yield rect, text


def _line_metrics(page: pymupdf.Page) -> dict[tuple, tuple[float, float]]:
    """Top of the capitals and bottom of the descenders of every text line,
    from the baseline and font size. Unlike the ink, these do not run into
    the next line when lines are set close together."""
    metrics = {}
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            spans = [span for span in line["spans"] if span["text"].strip()]
            if not spans:
                continue
            top = min(span["origin"][1] - CAP_HEIGHT * span["size"] for span in spans)
            bottom = max(span["origin"][1] + DESCENT * span["size"] for span in spans)
            metrics[tuple(round(v, 2) for v in line["bbox"])] = (top, bottom)
    return metrics


def _metric(metrics, rect: pymupdf.Rect):
    return metrics.get(tuple(round(v, 2) for v in rect))


def _key(text: str) -> str:
    return re.sub(r"\d+", "#", text)


def _box(rect: pymupdf.Rect):
    return tuple(round(value / 3) for value in rect)


def _art(page: pymupdf.Page):
    """Images and drawings near the top or bottom edge (logos, rules)."""
    height = page.rect.height
    boxes = [pymupdf.Rect(info["bbox"]) for info in page.get_image_info()]
    boxes += [drawing["rect"] for drawing in page.get_drawings()]
    return [
        rect
        for rect in boxes
        if (rect.y1 < height * 0.2 or rect.y0 > height * 0.8)
        and (rect.width > 6 or rect.height > 6)
    ]


def _repeated(doc, pages, marker, x_min, x_max):
    """Header and footer content: the same thing at the same place on most pages."""
    lines = defaultdict(list)
    art = Counter()
    for index in pages:
        seen = {}
        for rect, text in _lines(doc[index], x_min, x_max):
            if marker.match(text):
                continue
            seen.setdefault(_key(text), rect.y0)
        for key, y0 in seen.items():
            lines[key].append(y0)
        art.update({_box(rect) for rect in _art(doc[index])})
    needed = max(2, int(len(pages) * 0.6))
    repeated_lines = {}
    for key, ys in lines.items():
        middle = sorted(ys)[len(ys) // 2]
        if sum(1 for y in ys if abs(y - middle) <= LINE_DRIFT) >= needed:
            repeated_lines[key] = middle
    repeated_art = {box for box, count in art.items() if count >= needed}
    return repeated_lines, repeated_art


def _page_limits(page, repeated_lines, repeated_art, x_min, x_max):
    height = page.rect.height
    top, bottom = 0.0, height
    for rect, text in _lines(page, x_min, x_max):
        usual = repeated_lines.get(_key(text))
        if usual is None or abs(rect.y0 - usual) > LINE_DRIFT:
            continue
        if rect.y1 < height * 0.25:
            top = max(top, rect.y1)
        elif rect.y0 > height * 0.75:
            bottom = min(bottom, rect.y0)
    for rect in _art(page):
        if _box(rect) not in repeated_art:
            continue
        if rect.y1 < height * 0.2:
            top = max(top, rect.y1)
        elif rect.y0 > height * 0.8:
            bottom = min(bottom, rect.y0)
    return top, bottom - 1.5


def _cut_before(
    rows: list[bool],
    raster: PageRaster,
    rect: pymupdf.Rect,
    floor: int,
    above: float | None = None,
    counts: list[int] | None = None,
    row_top: float | None = None,
    between: tuple[float, float] | None = None,
):
    """Pixel row just above the line in rect.

    Line boxes in these papers overlap the line above, so the search starts
    in the middle of the line, where its letters are, and walks up through
    its own ink. Gaps thinner than MIN_GAP (under a dot, an accent, inside a
    fraction) are stepped over; the first real gap is where the cut goes.
    """
    min_gap = max(2, raster.to_px(MIN_GAP))
    middle = (rect.y0 + rect.y1) / 2
    row = min(len(rows) - 1, raster.to_px(middle))
    lowest = max(floor, raster.to_px(rect.y0 - MAX_LIFT))
    if above is not None:
        # never climb past the middle of the line above
        lowest = max(lowest, raster.to_px(above))
    fallback = floor
    if above is not None and counts is not None:
        # no clean gap: cut at the emptiest row between the two lines, the
        # lowest one if several are equally empty
        # search between the line above and the top of this whole row, so
        # the cut never falls inside this row (a numerator, an arrow)
        first = max(floor, raster.to_px(above))
        limit = middle if row_top is None else min(middle, row_top + 1)
        last = max(first, raster.to_px(limit))
        fallback = min(range(first, last + 1), key=lambda r: (counts[r], -r))
    if between is not None:
        # the lines touch: cut between the bottom of the letters above and
        # the top of the letters of this row, from the font measurements
        previous_bottom, this_top = between
        point = (previous_bottom + this_top) / 2 if previous_bottom < this_top else this_top
        fallback = max(floor, raster.to_px(point))
    # the middle can fall between rows of a short line; find its ink first
    probe = row
    while probe < min(len(rows) - 1, raster.to_px(rect.y1)) and not rows[probe]:
        probe += 1
    if rows[probe]:
        row = probe
    while row > lowest:
        if rows[row - 1]:
            row -= 1
            continue
        gap = row - 1
        while gap > lowest and not rows[gap - 1] and row - gap < min_gap:
            gap -= 1
        if row - gap >= min_gap:
            return max(floor, row - 1), True
        if gap <= lowest:
            break
        row = gap
    # the line touches the one above: cut halfway between them
    return fallback, row <= floor


def _reading_order(lines, tolerance: float = ROW_TOLERANCE):
    """Sort lines top to bottom, and left to right within one printed row.

    Returns (rect, text, row) items. Words on one row can have different
    boxes (a bold number next to a line with a fraction), so a line joins
    the row when its top, bottom or middle is close to the row's first line.
    """
    rows: list[list] = []
    for rect, text in sorted(lines, key=lambda item: item[0].y0):
        if rows:
            first = rows[-1][0]
            close = min(
                abs(rect.y0 - first.y0),
                abs(rect.y1 - first.y1),
                abs((rect.y0 + rect.y1) / 2 - (first.y0 + first.y1) / 2),
            )
            if close <= tolerance:
                rows[-1][1].append((rect, text))
                continue
        rows.append([rect, [(rect, text)]])
    return [
        (rect, text, number)
        for number, (_, row) in enumerate(rows)
        for rect, text in sorted(row, key=lambda item: item[0].x0)
    ]


def _column_lefts(xs: list[float]) -> list[float]:
    xs = sorted(xs)
    if not xs:
        return []
    groups = [[xs[0]]]
    for x in xs[1:]:
        if x - groups[-1][-1] > COLUMN_GAP:
            groups.append([x])
        else:
            groups[-1].append(x)
    return [min(group) for group in groups if len(group) >= len(xs) * 0.1]


OPTION_GROUP = r"([1-4a-dA-D](?:\s*\*?\s*(?:,|&|and|or|/)\s*[1-4a-dA-D])*)\s*\*?(?:\s*or\s*bonus)?"
NO_ANSWER = "no answer"


def _compile_answers(patterns: list[str]) -> list[re.Pattern]:
    return [re.compile(p.replace("{opt}", OPTION_GROUP), re.I) for p in patterns]


def _read_answer(
    text: str, patterns: list[re.Pattern], no_answer: re.Pattern | None
) -> tuple[Answer | str, bool]:
    """Returns (answer, found).

    The answer is a number, a list when more than one option is accepted, or
    NO_ANSWER when the solution says the question has no valid answer.
    """
    text = " ".join(text.split())
    best = None
    for pattern in patterns:
        match = pattern.search(text)
        if match and (best is None or match.start() < best.start()):
            best = match
    if best is None:
        if no_answer is not None and no_answer.search(text[:200]):
            return NO_ANSWER, True
        return None, False

    values = re.findall(r"[1-4a-dA-D]", best.group(1))
    options = sorted({LETTERS.get(v.lower()) or int(v) for v in values})
    return (options[0] if len(options) == 1 else options), True


def parse(doc: pymupdf.Document, raster: PageRaster, options: dict) -> ParseResult:
    opts = {**DEFAULTS, **(options or {})}
    result = ParseResult(questions=[], answers={})

    marker = re.compile(opts["marker"])
    end = re.compile(opts["end"]) if opts["end"] else None
    answer_patterns = _compile_answers(opts["answer"])
    no_answer = re.compile(opts["no_answer"], re.I) if opts["no_answer"] else None
    first, last = opts["pages"] or [1, len(doc)]
    pages = list(range(first - 1, min(last, len(doc))))
    width = doc[pages[0]].rect.width
    x_min, x_max = width * opts["region"][0], width * opts["region"][1]
    full_width = opts["region"][1] >= 1

    # where do the question numbers sit?
    candidates = []
    for index in pages:
        for rect, text in _lines(doc[index], x_min, x_max):
            if marker.match(text):
                candidates.append(rect.x0)
    lefts = _column_lefts(candidates)
    if opts["columns"]:
        # numbers inside formulas can look like a second column
        lefts = lefts[: opts["columns"]]
    if not lefts:
        result.errors.append("no question numbers found")
        return result
    result.notes.append(
        f"columns start at x = {', '.join(f'{x:.0f}' for x in lefts)} pt"
    )

    repeated_lines, repeated_art = _repeated(doc, pages, marker, x_min, x_max)

    current: ParsedQuestion | None = None
    is_open = False  # inside the body of the current question
    expected = 1  # next number printed in the paper
    offset = 0  # added to the printed number when numbering restarts
    section_size = 0
    solution: dict[int, str] = {}
    seen: set[int] = set()

    for index in pages:
        page = doc[index]
        top, bottom = _page_limits(page, repeated_lines, repeated_art, x_min, x_max)
        top = max(top, opts["header"])
        if bottom <= top:
            continue

        # start just below the last row of header ink
        full_rows = raster.row_ink(index, x_min, x_max)
        row = raster.to_px(top)
        stop = min(len(full_rows) - 1, raster.to_px(top + HEADER_OVERLAP))
        while row < stop and full_rows[row]:
            row += 1
        if not full_rows[row]:
            top = max(top, row / raster.scale)

        lines = [
            (rect, text)
            for rect, text in _lines(page, x_min, x_max)
            if top - 3 <= rect.y0 < bottom
        ]
        metrics = _line_metrics(page)

        for column, left in enumerate(lefts):
            x0 = left - COLUMN_PAD_LEFT
            if column + 1 < len(lefts):
                x1 = lefts[column + 1] - COLUMN_PAD_RIGHT
            elif full_width:
                x1 = page.rect.width - PAGE_MARGIN_RIGHT
            else:
                x1 = x_max - REGION_MARGIN
            # stop before a vertical rule drawn between the columns
            for drawing in page.get_drawings():
                rule = drawing["rect"]
                if (
                    column + 1 < len(lefts)
                    and rule.width < 3
                    and rule.height > page.rect.height * 0.4
                    and left + 100 < rule.x0 < x1 + 4
                ):
                    x1 = min(x1, rule.x0 - 3)
            rows = raster.row_ink(index, x0, x1)
            counts = raster.row_counts(index, x0, x1)
            page_art = [
                pymupdf.Rect(info["bbox"]) for info in page.get_image_info()
            ] + [drawing["rect"] for drawing in page.get_drawings()]
            floor = raster.to_px(top)
            ceiling = min(len(rows), raster.to_px(bottom))

            in_column = _reading_order(
                [(rect, text) for rect, text in lines if x0 - 2 <= rect.x0 < x1],
                opts["row_tolerance"],
            )
            column_lines = [(rect, text) for rect, text, _ in in_column]
            row_tops: dict[int, float] = {}
            letter_tops: dict[int, float] = {}
            letter_bottoms: dict[int, float] = {}
            for rect, _, row in in_column:
                row_tops[row] = min(row_tops.get(row, rect.y0), rect.y0)
                found = _metric(metrics, rect)
                if found:
                    letter_tops[row] = min(letter_tops.get(row, found[0]), found[0])
                    letter_bottoms[row] = max(letter_bottoms.get(row, found[1]), found[1])

            def between(row: int, previous_row: int | None):
                """Letters of the text row above and of this row; small
                pieces in between (a numerator) stay with this row."""
                if previous_row is None or row not in letter_tops:
                    return None
                if previous_row not in letter_bottoms:
                    return None
                # a piece in between that overlaps this row (a numerator)
                # belongs to it; a piece that does not (the end of the
                # previous solution) does not
                this_top = min(
                    [letter_tops[row]]
                    + [
                        letter_tops[other]
                        for other in range(previous_row + 1, row)
                        if other in letter_tops
                        and letter_bottoms.get(other, 0) > letter_tops[row]
                    ]
                )
                return letter_bottoms[previous_row], this_top

            # walk the column top to bottom and note where the state changes
            edges = [floor]
            states = [(current, is_open)]
            above = None  # middle of the text line above the current row
            above_row = None  # and its row
            row_text = None  # middle of the text line in the current row
            current_row = None
            for rect, text, row in in_column:
                if row != current_row:
                    if row_text is not None:
                        above, above_row = row_text, current_row
                    row_text, current_row = None, row
                previous = above
                # only text that starts near the column edge counts as the
                # line above; labels inside a drawing do not
                if rect.x0 <= left + TEXT_INDENT and row_text is None:
                    row_text = (rect.y0 + rect.y1) / 2
                found = marker.match(text)
                at_edge = abs(rect.x0 - left) <= MARKER_TOLERANCE
                number = int(found.group(1)) if found and at_edge else None

                accepted = False
                if number is not None:
                    if expected <= number <= expected + SKIP_AHEAD:
                        accepted = True
                    elif (
                        opts["restart"]
                        and number == 1
                        and section_size >= MIN_SECTION
                    ):
                        offset += expected - 1
                        section_size = 0
                        expected = 1
                        accepted = True

                if accepted:
                    # a figure that starts beside the line above and runs
                    # past this first line belongs to this question, labels
                    # and all; the text beside it is painted out later
                    figure = None
                    for art in page_art:
                        if (
                            art.x0 > left + TEXT_INDENT
                            and art.y0 < rect.y1
                            and art.y1 > rect.y0
                            and rect.y0 - art.y0 < LIFT_LIMIT
                            and art.height > 20
                        ):
                            figure = art if figure is None else figure | art
                    lifted = []
                    if figure is not None:
                        reach = pymupdf.Rect(figure) + (-6, -8, 6, 0)
                        lifted = [
                            other
                            for other, _ in column_lines
                            if reach.contains(other)
                            and (other.y0 + other.y1) / 2 < rect.y0
                        ]
                    start = rect
                    if figure is not None:
                        start = pymupdf.Rect(rect)
                        start.y0 = min([figure.y0] + [o.y0 for o in lifted])
                        start.y1 = start.y0 + 4
                    cut, clean = _cut_before(
                        rows, raster, start, edges[-1], previous, counts, row_tops[row],
                        between(row, above_row),
                    )
                    mask = None
                    if figure is not None:
                        figure_left = min([figure.x0] + [o.x0 for o in lifted]) - 3
                        beside = [
                            other
                            for other, _ in column_lines
                            if other.x1 <= figure_left + 3
                            and cut / raster.scale < (other.y0 + other.y1) / 2 < rect.y0
                        ]
                        if beside:
                            mask = pymupdf.Rect(
                                x0, cut / raster.scale, figure_left, rect.y0 - 0.5
                            )
                    if cut < edges[-1]:
                        cut = edges[-1]
                    final = offset + number
                    if not clean:
                        result.warnings.append(
                            f"Q{final}: no blank gap above it on page {index + 1}"
                        )
                    if final in seen:
                        result.errors.append(f"Q{final} appears twice")
                    seen.add(final)
                    current = ParsedQuestion(final)
                    if mask is not None:
                        current.pending_mask = (index, mask)
                    result.questions.append(current)
                    is_open = True
                    expected = number + 1
                    section_size += 1
                    edges.append(cut)
                    states.append((current, True))
                    continue

                is_end = (
                    end is not None
                    and is_open
                    and rect.x0 <= left + opts["end_indent"]
                    and end.match(text)
                )
                if is_end:
                    cut, _ = _cut_before(
                        rows, raster, rect, edges[-1], previous, counts, row_tops[row],
                        between(row, above_row),
                    )
                    if cut < edges[-1]:
                        cut = edges[-1]
                    is_open = False
                    edges.append(cut)
                    states.append((current, False))
                    solution[current.number] = text
                elif current is not None and not is_open:
                    kept = solution.get(current.number, "")
                    if len(kept) < SOLUTION_CHARS:
                        solution[current.number] = f"{kept} {text}"
            edges.append(ceiling)

            for position, (owner, active) in enumerate(states):
                y_start, y_end = edges[position], edges[position + 1]
                if owner is None or not active or y_end <= y_start:
                    continue
                rect = pymupdf.Rect(
                    x0, y_start / raster.scale, x1, y_end / raster.scale
                )
                masks = []
                pending = getattr(owner, "pending_mask", None)
                if pending and pending[0] == index and not owner.pieces:
                    masks = [pending[1]]
                if raster.ink_box(index, rect, masks) is not None:
                    owner.pieces.append(Piece(index, rect, masks))

    if opts["key"]:
        answers, problems = keys.read(opts["key"], doc)
        result.answers = answers
        result.warnings.extend(problems)
    else:
        for question in result.questions:
            text = solution.get(question.number)
            if text is None:
                result.errors.append(f"Q{question.number}: no answer line after it")
                continue
            answer, found = _read_answer(text, answer_patterns, no_answer)
            if answer == NO_ANSWER:
                result.answers[question.number] = None
                result.notes.append(f"Q{question.number}: marked as having no valid answer")
                continue
            if not found:
                result.errors.append(
                    f"Q{question.number}: cannot read the answer from "
                    f"'{' '.join(text.split())[:50]}'"
                )
                continue
            result.answers[question.number] = answer
    return result
