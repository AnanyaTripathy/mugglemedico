"""Cut a paper PDF into one image per question and write the paper JSON.

Usage (from the website folder):
    scripts/.venv/bin/python scripts/crop_paper.py 2000 2001
    scripts/.venv/bin/python scripts/crop_paper.py --all
    scripts/.venv/bin/python scripts/crop_paper.py 2014 --draft

Papers are described in scripts/sources.json, subject ranges in
scripts/subjects.json, accepted gaps in scripts/known_gaps.json and
watermarks in scripts/watermarks.json (run strip_watermark.py first).
The command exits with an error if any paper fails a check.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
from pathlib import Path

import pymupdf
from PIL import Image

from parsers import numbered_inline, qdot_keytable, scanned_columns
from parsers.base import PageRaster, ParsedQuestion, ParseResult, Piece

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
SOURCE_DIR = ROOT / "source-papers"
CLEAN_DIR = SCRIPTS / ".cache" / "clean"
SHEET_DIR = SCRIPTS / ".cache" / "sheets"
IMAGE_DIR = ROOT / "public" / "papers"
DATA_DIR = ROOT / "data" / "papers"
REPORT_DIR = SCRIPTS / "reports"

PARSERS = {
    qdot_keytable.NAME: qdot_keytable,
    numbered_inline.NAME: numbered_inline,
    scanned_columns.NAME: scanned_columns,
}

SCALE = 2.0  # output pixels per PDF point
PADDING = 10  # white border around a crop, in pixels
PIECE_GAP = 8  # space between stacked parts of one question, in pixels
MIN_HEIGHT = 24  # pixels; anything shorter is not a whole question
MAX_HEIGHT_RATIO = 1.1  # of the page height; taller means a missed marker
DEFAULT_LABELS = ["1", "2", "3", "4"]
DEFAULT_OPTION_MARKS = ["(1)", "(2)", "(3)", "(4)"]

# names that must never show up inside a question image; words that are also
# ordinary science terms (resonance, Allen's rule) only count in their
# branded spelling
BRANDING = re.compile(
    r"(?i:career\s*point|cp\s*tower|aakash|mycollegebag|a-?zshiksha|"
    r"examrace|careerguide|indiapmt|bestbiology|best\s+publication|"
    r"www\.|\.com\b|\.co\.in|\.ac\.in)|"
    r"RESONANCE|Resonance\s+Edu|ALLEN|Allen\s+Career|AMITY|Amity\s+Institute"
)
# an answer or solution line inside a crop means the question was cut too low
SOLUTION = re.compile(
    r"(?m)^\s*(?:Ans(?:wer)?\b\.?\s*[:.\[(]|Sol\b\s*[.:]|Sol\.|Correct choice)"
)


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def subject_for(number: int, ranges: dict[str, list[int]] | None) -> str | None:
    for subject, (first, last) in (ranges or {}).items():
        if first <= number <= last:
            return subject
    return None


def apply_overrides(result: ParseResult, overrides: dict) -> list[str]:
    """Hand fixes from scripts/overrides.json for things the PDF gets wrong.

    "answer"  the option to use when the PDF prints none (with "reason")
    "box"     [page, x0, y0, x1, y1] in PDF points, replaces the crop
    "boxes"   a list of boxes, for a question that runs over two pages
    """
    applied = []
    by_number = {question.number: question for question in result.questions}
    for key, fix in overrides.items():
        number = int(key)
        reason = fix.get("reason", "")
        if "answer" in fix:
            result.answers[number] = fix["answer"]
            # the error for this question's answer no longer applies
            result.errors = [
                e for e in result.errors if not e.startswith(f"Q{number}: ")
            ]
            applied.append(f"Q{number} answer {fix['answer']} ({reason})")
        if "box" in fix or "boxes" in fix:
            boxes = fix["boxes"] if "boxes" in fix else [fix["box"]]
            question = by_number.get(number)
            if question is None:
                question = ParsedQuestion(number)
                result.questions.append(question)
                result.questions.sort(key=lambda q: q.number)
            question.pieces = [
                Piece(page - 1, pymupdf.Rect(x0, y0, x1, y1))
                for page, x0, y0, x1, y1 in boxes
            ]
            pages = ", ".join(str(box[0]) for box in boxes)
            applied.append(f"Q{number} box page {pages} ({reason})")
    return applied


def render_question(
    question: ParsedQuestion, raster: PageRaster
) -> tuple[Image.Image | None, list[str]]:
    """Trim every part of a question and stack the parts into one image."""
    problems: list[str] = []
    parts = []
    kept = []
    for piece in question.pieces:
        box = raster.ink_box(piece.page, piece.rect, piece.masks)
        if box is None:
            continue
        origin = raster.to_px(piece.rect.x0)
        parts.append((piece.page, box, origin))
        kept.append(piece)
    if not parts:
        return None, ["no content found"]

    # keep every part aligned to the left edge of its own column
    left = min(box[0] - origin for _, box, origin in parts)
    right = max(box[2] - origin for _, box, origin in parts)
    width = right - left
    height = sum(box[3] - box[1] for _, box, _ in parts)
    height += PIECE_GAP * (len(parts) - 1)

    image = Image.new("RGB", (width + 2 * PADDING, height + 2 * PADDING), "white")
    y = PADDING
    for (page, box, origin), piece in zip(parts, kept):
        crop_box = (origin + left, box[1], origin + right, box[3])
        crop = raster.rgb(page).crop(crop_box)
        for mask in piece.masks:
            mx0, my0, mx1, my1 = raster.px_box(page, mask)
            crop.paste(
                "white",
                (
                    max(0, mx0 - crop_box[0]),
                    max(0, my0 - crop_box[1]),
                    max(0, min(crop.width, mx1 - crop_box[0])),
                    max(0, min(crop.height, my1 - crop_box[1])),
                ),
            )
        image.paste(crop, (PADDING, y))
        y += crop.height + PIECE_GAP

    if height < MIN_HEIGHT:
        problems.append(f"only {height}px tall")
    page_height = raster.gray(parts[0][0]).height
    if height > page_height * MAX_HEIGHT_RATIO:
        problems.append(f"{height}px tall, longer than a page")
    return image, problems


def question_text(doc: pymupdf.Document, question: ParsedQuestion) -> str:
    """Words whose middle lies inside the crop (line boxes overlap the next
    line, so a plain clip would pick up the line below)."""
    words = []
    for piece in question.pieces:
        for x0, y0, x1, y1, word, *_ in doc[piece.page].get_text("words"):
            middle = pymupdf.Point((x0 + x1) / 2, (y0 + y1) / 2)
            if piece.rect.contains(middle) and not any(
                mask.contains(middle) for mask in piece.masks
            ):
                words.append(word)
    return " ".join(words)


def has_figure(doc: pymupdf.Document, question: ParsedQuestion, drawings) -> bool:
    """Does the question contain a picture, a diagram or shading?"""
    for piece in question.pieces:
        page = doc[piece.page]
        for info in page.get_image_info():
            rect = pymupdf.Rect(info["bbox"]) & piece.rect
            if rect.width > 12 and rect.height > 12:
                return True
        if piece.page not in drawings:
            drawings[piece.page] = [d["rect"] for d in page.get_drawings()]
        inside = [r for r in drawings[piece.page] if piece.rect.contains(r)]
        if any(r.width > 14 and r.height > 14 for r in inside) or len(inside) >= 10:
            return True
    return False


def write_sheet(paper_id: str, title: str, numbers: list[int], total: int):
    """One page of thumbnails for checking figures by eye. Not part of the site."""
    SHEET_DIR.mkdir(parents=True, exist_ok=True)
    cells = "\n".join(
        f"<figure><figcaption>Q{n}</figcaption>"
        f'<img loading="lazy" src="../../../public/papers/{paper_id}/q{n}.webp">'
        f"</figure>"
        for n in numbers
    )
    page = f"""<!doctype html>
<meta charset="utf-8">
<title>{html.escape(title)} figures</title>
<style>
  body {{ font: 14px system-ui, sans-serif; margin: 16px; background: #dde3ec; }}
  main {{ columns: 3 380px; column-gap: 12px; }}
  figure {{ break-inside: avoid; margin: 0 0 12px; background: #fff; padding: 6px; }}
  figcaption {{ font-weight: 600; color: #a00; }}
  img {{ max-width: 100%; height: auto; display: block; }}
</style>
<h1>{html.escape(title)}: {len(numbers)} of {total} questions with a figure or shading</h1>
<main>
{cells}
</main>
"""
    (SHEET_DIR / f"{paper_id}.html").write_text(page, encoding="utf-8")


def parser_options(source: dict) -> dict:
    """The paper's options plus the number of questions it should have."""
    return {**source.get("options", {}), "total": source["questions"]}


def open_paper(pdf_path: Path, parser, source: dict) -> pymupdf.Document:
    """Open the PDF; a parser may first fix the pages (turn scans upright)."""
    doc = pymupdf.open(pdf_path)
    if hasattr(parser, "prepare"):
        doc = parser.prepare(doc, parser_options(source))
    return doc


def parse_paper(paper_id: str, source: dict):
    """Open a paper (the cleaned copy when it has a watermark) and find its
    questions, with hand fixes applied. Returns (doc, raster, result), or
    (None, None, None) when the PDF is not there."""
    pdf_path = SOURCE_DIR / source["pdf"]
    if paper_id in load_json(SCRIPTS / "watermarks.json", {}):
        pdf_path = CLEAN_DIR / f"{paper_id}.pdf"
    parser = PARSERS.get(source["parser"])
    if not pdf_path.exists() or parser is None:
        return None, None, None
    doc = open_paper(pdf_path, parser, source)
    raster = PageRaster(doc, SCALE)
    result = parser.parse(doc, raster, parser_options(source))
    overrides = load_json(SCRIPTS / "overrides.json", {}).get(paper_id, {})
    apply_overrides(result, overrides)
    return doc, raster, result


def process(paper_id: str, source: dict, args) -> bool:
    lines: list[str] = []
    errors: list[str] = []
    warnings: list[str] = []

    def log(text=""):
        lines.append(text)

    log(f"Paper {paper_id}: {source['title']}")
    log(f"Source: {source['pdf']}")

    options = source.get("options", {})
    labels = source.get("option_labels", DEFAULT_LABELS)
    option_marks = source.get("option_marks", DEFAULT_OPTION_MARKS)
    ranges = load_json(SCRIPTS / "subjects.json", {}).get(paper_id)
    known_gaps = load_json(SCRIPTS / "known_gaps.json", {}).get(paper_id, {})
    watermark = load_json(SCRIPTS / "watermarks.json", {}).get(paper_id)
    parser = PARSERS.get(source["parser"])
    overrides = load_json(SCRIPTS / "overrides.json", {}).get(paper_id, {})
    # questions the key says have no valid answer; shown with the reason
    # no answer key yet: the paper is cut but stays hidden from the site
    key_pending = options.get("key") == "pending"
    scanned = source["parser"] == scanned_columns.NAME
    dropped = {
        int(key): fix.get("reason", "")
        for key, fix in overrides.items()
        if "answer" in fix and fix["answer"] is None
    }

    pdf_path = SOURCE_DIR / source["pdf"]
    removed = None
    if watermark is not None:
        clean = load_json(CLEAN_DIR / f"{paper_id}.json", None)
        pdf_path = CLEAN_DIR / f"{paper_id}.pdf"
        if clean is None or clean.get("source") != source["pdf"]:
            errors.append("watermark not removed yet: run strip_watermark.py")
        else:
            removed = list(clean["removed"])
            for page in clean.get("unmarked", []):
                removed[page - 1] = removed[page - 1] or -1
            log(f"Watermark: {sum(max(0, n) for n in removed)} item(s) removed")

    result = ParseResult(questions=[], answers={})
    doc = None
    if errors:
        pass
    elif not pdf_path.exists():
        errors.append(f"PDF not found: {pdf_path}")
    elif parser is None:
        errors.append(f"unknown parser '{source['parser']}'")
    elif not ranges and not args.draft:
        errors.append("no subject ranges in scripts/subjects.json")
    else:
        doc = open_paper(pdf_path, parser, source)
        raster = PageRaster(doc, SCALE)
        result = parser.parse(doc, raster, parser_options(source))
        applied = apply_overrides(result, overrides)
        errors.extend(result.errors)
        warnings.extend(result.warnings)
        for line in applied:
            log(f"Override: {line}")
        if scanned:
            # every crop must start with its own number and stop before the next
            bad = scanned_columns.check_crops(doc, result.questions)
            log(f"Crop check (OCR of top and bottom): {len(result.questions) - len(bad)} ok, {len(bad)} failed")
            for number, problems in sorted(bad.items()):
                for problem in problems:
                    errors.append(f"Q{number}: crop check: {problem}")

    expected = source["questions"]
    numbers = [question.number for question in result.questions]
    found = set(numbers)
    missing = sorted(set(range(1, expected + 1)) - found)
    unexpected = sorted(found - set(range(1, expected + 1)))
    out_of_order = [
        b for a, b in zip(numbers, numbers[1:]) if b <= a and b not in unexpected
    ]

    accepted = [n for n in missing if str(n) in known_gaps]
    for number in missing:
        if str(number) not in known_gaps:
            errors.append(f"Q{number} not found")
    for number in unexpected:
        errors.append(f"unexpected question number Q{number}")
    for number in out_of_order:
        errors.append(f"Q{number} is out of order")

    out_dir = IMAGE_DIR / paper_id
    if doc is not None and not args.dry_run:
        if out_dir.exists():
            shutil.rmtree(out_dir)
        out_dir.mkdir(parents=True)

    questions = []
    multi_part = []
    no_options = []
    figures = []
    drawings: dict[int, list] = {}
    total_bytes = 0
    for question in sorted(result.questions, key=lambda q: q.number):
        number = question.number
        if number in unexpected or doc is None:
            continue

        image, problems = render_question(question, raster)
        for problem in problems:
            errors.append(f"Q{number}: {problem}")
        if image is None:
            continue
        if len(question.pieces) > 1:
            multi_part.append(number)
        if has_figure(doc, question, drawings):
            figures.append(number)

        if removed is not None:
            for page in sorted({piece.page for piece in question.pieces}):
                if removed[page] == 0:
                    errors.append(
                        f"Q{number}: page {page + 1} had no watermark removed"
                    )

        # a scan has no text layer; read the finished crop for the checks
        text = scanned_columns.ocr_text(image) if scanned else question_text(doc, question)
        brand = BRANDING.search(text)
        if brand:
            errors.append(f"Q{number}: branding text '{brand.group(0)}' in crop")
        solution = SOLUTION.search(text)
        if solution and source["parser"] == numbered_inline.NAME:
            errors.append(
                f"Q{number}: answer or solution text "
                f"'{solution.group(0).strip()}' in crop"
            )
        squeezed = re.sub(r"\s+", "", text)
        if scanned:
            pass  # OCR of "(1)" is too unreliable for this check
        elif not all(re.sub(r"\s+", "", mark) in squeezed for mark in option_marks):
            no_options.append(number)

        subject = subject_for(number, ranges)
        if subject is None and not args.draft:
            errors.append(f"Q{number}: no subject range covers it")

        correct = result.answers.get(number)
        gap = known_gaps.get(f"answer:{number}")
        if key_pending:
            pass
        elif number not in result.answers:
            errors.append(f"Q{number}: no answer in the key")
        elif correct is None and not gap and number not in dropped:
            errors.append(f"Q{number}: answer in the key is not usable")

        if not args.dry_run:
            target = out_dir / f"q{number}.webp"
            image.save(target, "WEBP", lossless=True, method=6)
            total_bytes += target.stat().st_size

        questions.append(
            {
                "id": f"{paper_id}-q{number}",
                "year": source["year"],
                "exam": source["exam"],
                "subject": subject,
                "number": number,
                "image": f"/papers/{paper_id}/q{number}.webp",
                "width": image.width,
                "height": image.height,
                "correct": correct,
                **({"note": dropped[number]} if number in dropped else {}),
            }
        )

    extra_answers = sorted(set(result.answers) - found - set(accepted))
    for number in extra_answers:
        warnings.append(f"answer key has Q{number} but no such question was cropped")

    ok = not errors
    log(f"Parser: {source['parser']}")
    for note in result.notes:
        log(f"  {note}")
    log()
    log(f"Questions expected : {expected}")
    log(f"Questions found    : {len(found - set(unexpected))}")
    log(f"Missing numbers    : {missing or 'none'}")
    for number in accepted:
        log(f"  Q{number} accepted as a known gap: {known_gaps[str(number)]}")
    log(f"Answers in key     : {'pending, no key yet' if key_pending else len(result.answers)}")
    unmapped = [
        q["number"]
        for q in questions
        if q["number"] not in result.answers and not key_pending
    ]
    log(f"Answers not mapped : {unmapped or 'none'}")
    if questions:
        heights = sorted(q["height"] for q in questions)
        widths = sorted(q["width"] for q in questions)
        log(
            f"Image size (px)    : width {widths[0]}-{widths[-1]}, "
            f"height {heights[0]}-{heights[-1]}, "
            f"median height {heights[len(heights) // 2]}"
        )
    if total_bytes:
        log(f"Image files        : {total_bytes / 1024 / 1024:.1f} MB")
    log(f"Split over columns : {multi_part or 'none'}")
    if scanned:
        log("No (1)-(4) in text : not checked on a scan; see the figure sheet")
    else:
        log(f"No (1)-(4) in text : {no_options or 'none'}  (check these by eye)")
    log()
    log(f"Errors ({len(errors)})")
    for error in errors:
        log(f"  - {error}")
    log(f"Warnings ({len(warnings)})")
    for warning in warnings:
        log(f"  - {warning}")
    log()
    held = " (held: answer key pending, not shown on the site)" if key_pending else ""
    log(f"Result: {'OK' if ok else 'FAILED'}{held}{' (draft)' if args.draft else ''}")

    report = "\n".join(lines) + "\n"
    print(report)
    if args.dry_run:
        return ok

    if questions and (args.draft or watermark is not None):
        write_sheet(paper_id, source["title"], figures, len(questions))
    if args.draft:
        # a draft only writes images and the figure sheet, never site data
        return ok

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / f"{paper_id}.txt").write_text(report, encoding="utf-8")

    paper = {
        "id": paper_id,
        "year": source["year"],
        "exam": source["exam"],
        "title": source["title"],
        "questions": questions,
        "missing": [
            {
                "number": number,
                "subject": subject_for(number, ranges),
                "reason": known_gaps[str(number)],
            }
            for number in accepted
        ],
    }
    if labels != DEFAULT_LABELS:
        paper["optionLabels"] = labels
    write_json(DATA_DIR / f"{paper_id}.json", paper)

    index_path = DATA_DIR / "index.json"
    index = [e for e in load_json(index_path, []) if e["id"] != paper_id]
    index.append(
        {
            "id": paper_id,
            "year": source["year"],
            "exam": source["exam"],
            "title": source["title"],
            "questionCount": len(questions),
            # a paper that failed a check is never shown on the site
            "available": ok and not key_pending,
        }
    )
    index.sort(key=lambda entry: (-entry["year"], entry["id"]))
    write_json(index_path, index)
    return ok


def main() -> int:
    pymupdf.TOOLS.mupdf_display_errors(False)
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("papers", nargs="*", help="paper ids from sources.json")
    parser.add_argument("--all", action="store_true", help="process every paper")
    parser.add_argument(
        "--dry-run", action="store_true", help="check only, write nothing"
    )
    parser.add_argument(
        "--draft",
        action="store_true",
        help="write images and the figure sheet only; subject ranges not needed",
    )
    args = parser.parse_args()

    sources = load_json(SCRIPTS / "sources.json", {})
    ids = list(sources) if args.all else args.papers
    if not ids:
        parser.error("give one or more paper ids, or --all")

    failed = []
    for paper_id in ids:
        if paper_id not in sources:
            print(f"{paper_id}: not in scripts/sources.json")
            failed.append(paper_id)
            continue
        if not process(paper_id, sources[paper_id], args):
            failed.append(paper_id)

    if failed:
        print(f"FAILED: {', '.join(failed)}")
        return 1
    print(f"All {len(ids)} paper(s) passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
