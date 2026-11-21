# Paper crop scripts

Turns a paper PDF into one image per question plus the paper JSON the site reads.

## Setup

```bash
python3 -m venv scripts/.venv
scripts/.venv/bin/pip install -r scripts/requirements.txt
```

Put the source PDFs in `source-papers/` (not committed).

## Source PDFs

The source PDFs are kept in the MuggleMedico Google Drive folder, not in git.
To rebuild a paper, copy its PDF from there into `source-papers/` (in the
`website` folder) under the file name given in `sources.json`. The question
images in `public/papers/` are committed, so building the site does not need
the PDFs.

## Run

From the `website` folder:

```bash
scripts/.venv/bin/python scripts/crop_paper.py 2000 2001   # some papers
scripts/.venv/bin/python scripts/crop_paper.py --all       # every paper
scripts/.venv/bin/python scripts/crop_paper.py 2000 --dry-run   # check only
```

Output:

- `public/papers/<id>/q<n>.webp` question images at 2x (committed)
- `data/papers/<id>.json` questions with subject, image size and correct option
- `data/papers/index.json` list of papers; `available` is true only if the paper passed
- `scripts/reports/<id>.txt` what was found and every error or warning

The command exits with an error if any paper fails.

## Config files

- `sources.json` one entry per paper: PDF file, exam, year, title, parser, number of questions
- `subjects.json` question number ranges per subject for each paper
- `known_gaps.json` question numbers that are accepted as missing, with the reason

## Checks

A paper fails when:

- a question number is missing and is not listed in `known_gaps.json`
- a number appears twice, out of order, or outside the expected range
- a question has no answer in the key, or the answer is not 1-4
- a crop is empty, too short, or longer than a page
- a coaching name or web address is found in the text inside a crop
- a question number has no subject range

The report also lists questions that continue in the next column and questions
where the option labels (1)-(4) were not found in the text. These are not
errors; look at them once by eye.

## Parsers

Each PDF layout has its own parser in `parsers/`. A parser returns the page
regions for every question and the answer key; cropping, trimming and output
are shared.

- `qdot_keytable` AIPMT 2000-2006: two columns, questions start with `Q.<n>`,
  answer key table after the last question.

To add a layout, add a module with a `NAME` and a `parse(doc, raster)` function
and register it in `PARSERS` in `crop_paper.py`.

## Questions as text

```bash
scripts/.venv/bin/python scripts/extract_text.py 2000
scripts/.venv/bin/python scripts/review_server.py   # then open http://127.0.0.1:4320/?paper=2000
```

`extract_text.py` reads the text layer inside each question's crop box and
writes `data/text/<id>.json`: the stem, an optional figure and the four
options, each made of parts. A line it cannot read with certainty (a fraction,
a root, a vector arrow, an unknown character) becomes a small image of that
line in `public/papers/<id>/parts/`. A question it cannot split stays the
full crop.

A part is approved automatically only when it is plain text: no sub or
superscript, no character from a symbol font, and not cut out of a longer
line. The review page shows the rest next to the original; keys A (approve),
I (turn the selected part into an image), X (keep the full crop).

The site shows a question as text only when every part is approved;
otherwise it shows the crop as before. `TEXT_PREVIEW=1 npm run build` shows
unreviewed questions as text too, for checking locally. Never deploy that
build.
