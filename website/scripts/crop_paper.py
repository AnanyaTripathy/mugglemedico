"""Cut a paper PDF into one image per question and write the paper JSON.

Usage (from the website folder):
    scripts/.venv/bin/python scripts/crop_paper.py 2000 2001
    scripts/.venv/bin/python scripts/crop_paper.py --all

Papers are described in scripts/sources.json, subject ranges in
scripts/subjects.json and accepted gaps in scripts/known_gaps.json.
The command exits with an error if any paper fails a check.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

import pymupdf
from PIL import Image

from parsers import qdot_keytable
from parsers.base import PageRaster, ParsedQuestion, ParseResult

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
SOURCE_DIR = ROOT / "source-papers"
IMAGE_DIR = ROOT / "public" / "papers"
DATA_DIR = ROOT / "data" / "papers"
REPORT_DIR = SCRIPTS / "reports"

PARSERS = {qdot_keytable.NAME: qdot_keytable}

SCALE = 2.0  # output pixels per PDF point
PADDING = 10  # white border around a crop, in pixels
PIECE_GAP = 8  # space between stacked parts of one question, in pixels
MIN_HEIGHT = 24  # pixels; anything shorter is not a whole question
MAX_HEIGHT_RATIO = 1.1  # of the page height; taller means a missed marker

# names that must never show up inside a question image; words that are also
# ordinary science terms (resonance, Allen's rule) only count in their
# branded spelling
BRANDING = re.compile(
    r"(?i:career\s*point|cp\s*tower|aakash|mycollegebag|a-?zshiksha|"
    r"examrace|careerguide|indiapmt|www\.|\.com\b|\.co\.in|\.ac\.in)|"
    r"RESONANCE|Resonance\s+Edu|ALLEN|Allen\s+Career|AMITY|Amity\s+Institute"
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


def subject_for(number: int, ranges: dict[str, list[int]]) -> str | None:
    for subject, (first, last) in ranges.items():
        if first <= number <= last:
            return subject
    return None


def render_question(
    question: ParsedQuestion, raster: PageRaster
) -> tuple[Image.Image | None, list[str]]:
    """Trim every part of a question and stack the parts into one image."""
    problems: list[str] = []
    parts = []
    for piece in question.pieces:
        box = raster.ink_box(piece.page, piece.rect)
        if box is None:
            continue
        origin = raster.to_px(piece.rect.x0)
        parts.append((piece.page, box, origin))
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
    for page, box, origin in parts:
        crop = raster.rgb(page).crop(
            (origin + left, box[1], origin + right, box[3])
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
    return "\n".join(
        doc[piece.page].get_text("text", clip=piece.rect) for piece in question.pieces
    )


def process(paper_id: str, source: dict, args) -> bool:
    lines: list[str] = []
    errors: list[str] = []
    warnings: list[str] = []

    def log(text=""):
        lines.append(text)

    pdf_path = SOURCE_DIR / source["pdf"]
    log(f"Paper {paper_id}: {source['title']}")
    log(f"Source: {source['pdf']}")

    ranges = load_json(SCRIPTS / "subjects.json", {}).get(paper_id)
    known_gaps = load_json(SCRIPTS / "known_gaps.json", {}).get(paper_id, {})
    parser = PARSERS.get(source["parser"])

    result = ParseResult(questions=[], answers={})
    doc = None
    if not pdf_path.exists():
        errors.append(f"PDF not found: {pdf_path}")
    elif parser is None:
        errors.append(f"unknown parser '{source['parser']}'")
    elif not ranges:
        errors.append("no subject ranges in scripts/subjects.json")
    else:
        doc = pymupdf.open(pdf_path)
        raster = PageRaster(doc, SCALE)
        result = parser.parse(doc, raster)
        errors.extend(result.errors)
        warnings.extend(result.warnings)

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

        text = question_text(doc, question)
        brand = BRANDING.search(text)
        if brand:
            errors.append(f"Q{number}: branding text '{brand.group(0)}' in crop")
        if not all(f"({option})" in text for option in "1234"):
            no_options.append(number)

        subject = subject_for(number, ranges)
        if subject is None:
            errors.append(f"Q{number}: no subject range covers it")

        correct = result.answers.get(number)
        if number not in result.answers:
            errors.append(f"Q{number}: no answer in the key")
        elif correct is None and f"answer:{number}" not in known_gaps:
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
    if accepted:
        for number in accepted:
            log(f"  Q{number} accepted as a known gap: {known_gaps[str(number)]}")
    log(f"Answers in key     : {len(result.answers)}")
    unmapped = [q["number"] for q in questions if q["number"] not in result.answers]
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
    log(f"No (1)-(4) in text : {no_options or 'none'}  (check these by eye)")
    log()
    log(f"Errors ({len(errors)})")
    for error in errors:
        log(f"  - {error}")
    log(f"Warnings ({len(warnings)})")
    for warning in warnings:
        log(f"  - {warning}")
    log()
    log(f"Result: {'OK' if ok else 'FAILED'}")

    report = "\n".join(lines) + "\n"
    print(report)
    if args.dry_run:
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
            "available": ok,
        }
    )
    index.sort(key=lambda entry: (-entry["year"], entry["id"]))
    write_json(index_path, index)
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("papers", nargs="*", help="paper ids from sources.json")
    parser.add_argument("--all", action="store_true", help="process every paper")
    parser.add_argument(
        "--dry-run", action="store_true", help="check only, write nothing"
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
