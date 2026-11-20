"""Write a copy of a paper PDF without its watermark.

Usage (from the website folder):
    scripts/.venv/bin/python scripts/strip_watermark.py 2014 2017
    scripts/.venv/bin/python scripts/strip_watermark.py --all

What to remove is listed per paper in scripts/watermarks.json:
    "forms"   object numbers of reusable drawings to blank out
    "images"  object numbers of images to blank out
    "colors"  fill or stroke colours; shapes, text and inline images painted
              in exactly these colours are dropped from every page
    "fonts"   object numbers of fonts whose text is dropped
    "redact_fonts"  font name prefixes; text in these fonts is cut out (stamps
              drawn as text in a symbol font)
    "unmarked_pages"  pages that have no watermark in the original
    "rebuild"  for pages that are one flat picture: keep only that picture,
              turn tinted ink white and paint over matching lines (see
              rebuild_pages); the painted-over text is kept in <id>.json

The cleaned PDF goes to scripts/.cache/clean/<id>.pdf with a <id>.json next
to it that records how many things were removed on each page. crop_paper.py
uses the cleaned copy and refuses a page that has questions but no removals.
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import pikepdf
import pymupdf

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
SOURCE_DIR = ROOT / "source-papers"
CLEAN_DIR = SCRIPTS / ".cache" / "clean"

FILL = {"g", "rg", "k", "sc", "scn"}
STROKE = {"G", "RG", "K", "SC", "SCN"}
PATH = {"m", "l", "c", "v", "y", "h", "re"}
CLIP = {"W", "W*"}
PAINT_FILL = {"f", "F", "f*"}
PAINT_STROKE = {"S", "s"}
PAINT_BOTH = {"B", "B*", "b", "b*"}
SHOW_TEXT = {"Tj", "TJ", "'", '"'}


def colour(operands) -> tuple | None:
    try:
        return tuple(round(float(value), 2) for value in operands)
    except (TypeError, ValueError):
        return None


def strip_colours(
    pdf: pikepdf.Pdf, colours: set[tuple], fonts: set[int] | None = None
) -> list[int]:
    """Drop everything painted in one of the colours, and text set in one of
    the fonts. Returns removals per page."""
    fonts = fonts or set()
    removed = []
    for page in pdf.pages:
        font_ids = {}
        resources = page.get("/Resources", {})
        for name, font in dict(resources.get("/Font", {})).items():
            try:
                font_ids[str(name)] = font.objgen[0]
            except AttributeError:
                pass
        font = None
        fill = stroke = None
        stack, path, kept, count = [], [], [], 0
        for item in pikepdf.parse_content_stream(page):
            if isinstance(item, pikepdf.ContentStreamInlineImage):
                if fill in colours:
                    count += 1
                else:
                    kept.append(item)
                continue
            op = str(item.operator)
            if op == "q":
                stack.append((fill, stroke))
            elif op == "Q" and stack:
                fill, stroke = stack.pop()
            elif op in FILL:
                fill = colour(item.operands)
            elif op in STROKE:
                stroke = colour(item.operands)
            elif op == "Tf" and item.operands:
                font = font_ids.get(str(item.operands[0]))

            if op in PATH or op in CLIP:
                path.append(item)
                continue
            if op in PAINT_FILL or op in PAINT_STROKE or op in PAINT_BOTH or op == "n":
                clipping = any(str(part.operator) in CLIP for part in path)
                drop = (
                    (op in PAINT_FILL and fill in colours)
                    or (op in PAINT_STROKE and stroke in colours)
                    or (op in PAINT_BOTH and fill in colours)
                )
                if drop and not clipping:
                    count += 1
                else:
                    kept.extend(path)
                    kept.append(item)
                path = []
                continue
            if path:
                kept.extend(path)
                path = []
            if op in SHOW_TEXT and (fill in colours or font in fonts):
                count += 1
                continue
            kept.append(item)
        kept.extend(path)
        if count:
            page.Contents = pdf.make_stream(pikepdf.unparse_content_stream(kept))
        removed.append(count)
    return removed


def strip_objects(src: Path, target: Path, forms: list[int], images: list[int]):
    """Blank reusable drawings and images. Returns removals per page.

    This runs on the original file, because object numbers change once the
    file has been rewritten.
    """
    doc = pymupdf.open(src)
    removed = []
    for page in doc:
        used = {item[0] for item in page.get_xobjects()}
        used |= {item[0] for item in page.get_images(full=True)}
        removed.append(sum(1 for xref in forms + images if xref in used))
    for xref in forms:
        doc.update_stream(xref, b" ")
    for xref in images:
        doc[0].delete_image(xref)
    doc.save(target)
    doc.close()
    return removed


def redact_fonts(target: Path, prefixes: tuple[str, ...]) -> list[int]:
    """Remove text set in fonts whose name starts with one of the prefixes.

    Used for stamps drawn as text in a symbol font: only the text inside each
    stamp's box is removed, pictures and lines are left alone.
    """
    doc = pymupdf.open(target)
    removed = []
    for page in doc:
        count = 0
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    if span["font"].startswith(prefixes):
                        page.add_redact_annot(span["bbox"])
                        count += 1
        if count:
            page.apply_redactions(
                images=pymupdf.PDF_REDACT_IMAGE_NONE,
                graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
                text=pymupdf.PDF_REDACT_TEXT_REMOVE,
            )
        removed.append(count)
    temp = target.with_suffix(".tmp.pdf")
    doc.save(temp)
    doc.close()
    temp.replace(target)
    return removed


def rebuild_pages(src: Path, target: Path, spec: dict) -> tuple[list[int], list[dict]]:
    """For papers whose pages are one flat picture each: write new pages that
    hold only the largest picture of each page (adverts, logos and footers
    placed around it are left out), with tinted ink turned white (a coloured
    watermark or logo) and printed lines matching spec["blank_lines"] painted
    over (answers printed under each question).

    spec: {"tint": 18, "blank_lines": "^Ans\\\\b"}
        tint         a pixel whose red is this much above its blue is tint
        blank_lines  regex for the OCR text of a line to paint over

    Returns removals per page and the lines that were painted over, with
    their text, so they can be checked against the answer key."""
    import re
    import subprocess
    import tempfile

    import numpy as np
    from PIL import Image

    tint = spec.get("tint", 18)
    pattern = re.compile(spec["blank_lines"]) if spec.get("blank_lines") else None
    doc = pymupdf.open(src)
    out = pymupdf.open()
    removed, blanked = [], []
    for index, page in enumerate(doc):
        infos = page.get_image_info(xrefs=True)
        new = out.new_page(width=page.rect.width, height=page.rect.height)
        if not infos:
            removed.append(0)
            continue
        main = max(infos, key=lambda i: pymupdf.Rect(i["bbox"]).get_area())
        pix = pymupdf.Pixmap(doc, main["xref"])
        if pix.n - pix.alpha != 3:
            pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
        image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        rgb = np.array(image).astype(int)
        mask = (rgb[:, :, 0] - rgb[:, :, 2]) > tint
        rgb[mask] = 255
        count = int(mask.any())
        image = Image.fromarray(rgb.astype(np.uint8))
        if pattern is not None:
            # each half of the page on its own: tesseract keeps the lines of
            # two columns apart better that way
            reach = int(image.width * spec.get("reach", 0.25))
            halves = [(0, image.width // 2), (image.width // 2, image.width)]
            found = []
            for left_edge, right_edge in halves:
                part = image.crop((left_edge, 0, right_edge, image.height))
                # a block of text (6) and loose words (11) each miss a few
                for psm in ("6", "11"):
                    with tempfile.TemporaryDirectory() as tmp:
                        path = Path(tmp) / "half.png"
                        part.save(path)
                        tsv = subprocess.run(
                            ["tesseract", str(path), "-", "--psm", psm, "tsv"],
                            capture_output=True,
                        ).stdout.decode("utf-8", "replace")
                    for row in tsv.splitlines()[1:]:
                        cells = row.split("\t")
                        if len(cells) < 12 or not pattern.search(cells[11]):
                            continue
                        left, top, width, height = map(int, cells[6:10])
                        x = left_edge + left
                        if any(abs(x - f[0]) < 30 and abs(top - f[1]) < 15 for f in found):
                            continue
                        found.append((x, top, height, right_edge))
            box_scale = pymupdf.Rect(main["bbox"]).width / image.width
            for x0, top, height, right_edge in sorted(found, key=lambda f: (f[0] > image.width // 2, f[1])):
                # the whole answer: the word and the option(s) after it
                band = (max(0, x0 - 6), max(0, top - 6), min(right_edge, x0 + reach), top + height + 6)
                crop = image.crop(band)
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "band.png"
                    crop.save(path)
                    text = subprocess.run(
                        ["tesseract", str(path), "-", "--psm", "7"],
                        capture_output=True,
                    ).stdout.decode("utf-8", "replace").strip()
                rgb = np.array(image)
                rgb[band[1] : band[3], band[0] : band[2]] = 255
                image = Image.fromarray(rgb)
                count += 1
                blanked.append(
                    {
                        "page": index + 1,
                        "x": round(main["bbox"][0] + band[0] * box_scale, 1),
                        "y": round(main["bbox"][1] + band[1] * box_scale, 1),
                        "text": text,
                    }
                )
        buffer = Path(tempfile.mkstemp(suffix=".png")[1])
        image.save(buffer)
        new.insert_image(pymupdf.Rect(main["bbox"]), filename=str(buffer))
        buffer.unlink()
        removed.append(count)
    out.save(target)
    return removed, blanked


def process(paper_id: str, source: dict, rules: dict) -> bool:
    src = SOURCE_DIR / source["pdf"]
    if not src.exists():
        print(f"{paper_id}: PDF not found: {src}")
        return False
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    target = CLEAN_DIR / f"{paper_id}.pdf"

    blanked = []
    if rules.get("rebuild"):
        rebuilt, blanked = rebuild_pages(src, target, rules["rebuild"])
        src = target.with_suffix(".rebuilt.pdf")
        target.replace(src)
    forms, images = rules.get("forms", []), rules.get("images", [])
    by_object = strip_objects(src, target, forms, images)
    if rules.get("rebuild"):
        src.unlink()
        by_object = [a + b for a, b in zip(by_object, rebuilt)]

    colours = {tuple(value) for value in rules.get("colors", [])}
    fonts = set(rules.get("fonts", []))
    by_colour = [0] * len(by_object)
    if colours or fonts:
        with pikepdf.open(target, allow_overwriting_input=True) as pdf:
            by_colour = strip_colours(pdf, colours, fonts)
            pdf.save(target)

    by_font = [0] * len(by_object)
    if rules.get("redact_fonts"):
        by_font = redact_fonts(target, tuple(rules["redact_fonts"]))

    removed = [a + b + c for a, b, c in zip(by_colour, by_object, by_font)]
    (CLEAN_DIR / f"{paper_id}.json").write_text(
        json.dumps(
            {
                "source": source["pdf"],
                "removed": removed,
                "unmarked": rules.get("unmarked_pages", []),
                **({"blanked": blanked} if rules.get("rebuild") else {}),
            }
        )
        + "\n",
        encoding="utf-8",
    )
    untouched = [index + 1 for index, count in enumerate(removed) if count == 0]
    print(
        f"{paper_id}: removed {sum(removed)} item(s) on "
        f"{len(removed) - len(untouched)} of {len(removed)} pages; "
        f"pages with nothing removed: {untouched or 'none'}"
    )
    return True


def main() -> int:
    warnings.filterwarnings("ignore")
    pymupdf.TOOLS.mupdf_display_errors(False)

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("papers", nargs="*", help="paper ids from watermarks.json")
    parser.add_argument("--all", action="store_true", help="every listed paper")
    args = parser.parse_args()

    sources = json.loads((SCRIPTS / "sources.json").read_text(encoding="utf-8"))
    rules = json.loads((SCRIPTS / "watermarks.json").read_text(encoding="utf-8"))
    ids = list(rules) if args.all else args.papers
    if not ids:
        parser.error("give one or more paper ids, or --all")

    failed = []
    for paper_id in ids:
        if paper_id not in rules or paper_id not in sources:
            print(f"{paper_id}: not in watermarks.json and sources.json")
            failed.append(paper_id)
        elif not process(paper_id, sources[paper_id], rules[paper_id]):
            failed.append(paper_id)
    if failed:
        print(f"FAILED: {', '.join(failed)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
