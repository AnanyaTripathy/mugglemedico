# Review tracker

Mark `[x]` when a paper is fully reviewed. Write anything odd in Notes.

## Start the review page

```
cd ~/Desktop/2026-projects/mugglemedico.com/website
scripts/.venv/bin/python scripts/review_server.py
```

Keys: `A` approve, `↑` `↓` pick a line, `I` that line to image, `X` whole question as image, `J` / `K` next / previous.
Stop the server with `Ctrl + C`, then build and push the preview again.

## Rules

- Don't review a paper while Claude Code is running extraction on it.
- Do `2016-phase-1` and `2016-phase-2` last.
- Not sure about a question? Press `X`. An image is always safe.

## Papers

| Paper ID | Review link | Done | Notes |
|---|---|---|---|
| `2000` | http://127.0.0.1:4320/?paper=2000 | [x] | |
| `2001` | http://127.0.0.1:4320/?paper=2001 | [ ] | |
| `2002` | http://127.0.0.1:4320/?paper=2002 | [ ] | |
| `2003` | http://127.0.0.1:4320/?paper=2003 | [ ] | |
| `2004` | http://127.0.0.1:4320/?paper=2004 | [ ] | |
| `2005` | http://127.0.0.1:4320/?paper=2005 | [ ] | |
| `2006` | http://127.0.0.1:4320/?paper=2006 | [ ] | |
| `2007` | http://127.0.0.1:4320/?paper=2007 | [ ] | |
| `2008` | http://127.0.0.1:4320/?paper=2008 | [ ] | |
| `2009` | http://127.0.0.1:4320/?paper=2009 | [ ] | |
| `2010-pre` | http://127.0.0.1:4320/?paper=2010-pre | [ ] | |
| `2010-mains` | http://127.0.0.1:4320/?paper=2010-mains | [ ] | |
| `2011-pre` | http://127.0.0.1:4320/?paper=2011-pre | [ ] | |
| `2011-mains` | http://127.0.0.1:4320/?paper=2011-mains | [ ] | |
| `2012-pre` | http://127.0.0.1:4320/?paper=2012-pre | [ ] | |
| `2012-mains` | http://127.0.0.1:4320/?paper=2012-mains | [ ] | |
| `2013` | http://127.0.0.1:4320/?paper=2013 | [ ] | |
| `2014` | http://127.0.0.1:4320/?paper=2014 | [ ] | |
| `2015` | http://127.0.0.1:4320/?paper=2015 | [ ] | |
| `2016-phase-1` | http://127.0.0.1:4320/?paper=2016-phase-1 | [ ] | |
| `2016-phase-2` | http://127.0.0.1:4320/?paper=2016-phase-2 | [ ] | |
| `2017` | http://127.0.0.1:4320/?paper=2017 | [ ] | |
| `2018` | http://127.0.0.1:4320/?paper=2018 | [ ] | |
| `2019` | http://127.0.0.1:4320/?paper=2019 | [ ] | Scanned: text read by OCR, nothing pre-approved; check every line against the crop. Q117, Q138, Q177 kept as full image. |
| `2019-odisha` | http://127.0.0.1:4320/?paper=2019-odisha | [ ] | Booklet H1. Answers from the PDF's inline key. Q40 (key prints "4 #") and Q65 (key prints "2*") held with no answer until checked. |
| `2020` | http://127.0.0.1:4320/?paper=2020 | [ ] | Scanned, booklet H1: text read by OCR, nothing pre-approved; check every line against the crop. Answers from NTA final key (H1 column), none dropped or multi-answer. Kept as full image (match tables, structures in options): Q5, Q8, Q14, Q21, Q25, Q38, Q49, Q56, Q60, Q64, Q66, Q68, Q74, Q82, Q84, Q91, Q99, Q101, Q111, Q119, Q124, Q134, Q135, Q142, Q147, Q148, Q150, Q157, Q160, Q172, Q177, Q178. |
| `2020-re` | http://127.0.0.1:4320/?paper=2020-re | [ ] | Re-NEET, booklet W2. Answers from the PDF's inline key; none unclear. |
| `2021` | http://127.0.0.1:4320/?paper=2021 | [ ] | Code O1, 200 questions (Section B included). Options labelled (a)-(d). Answers from the PDF's inline key; none unclear. |
| `2022` | http://127.0.0.1:4320/?paper=2022 | [ ] | Code Q6, 200 questions. Physics and chemistry print (1)-(4), biology prints (a)-(d); the site shows 1-4 for all. Answers from the PDF's inline key. Q34 bonus in the key. Q121 prints a fifth option (e) and the key gives (e): held without an answer. |
| `2023` | http://127.0.0.1:4320/?paper=2023 | [ ] | 200 questions. Options labelled (a)-(d). Answers from the PDF's inline key. Q30: key says none of the options is correct. |
| `2023-manipur` | http://127.0.0.1:4320/?paper=2023-manipur | [ ] | Manipur paper, code A1, 200 questions. Answers from the PDF's inline key. Q31 (key prints "2*") held without an answer until checked. |
| `2024` | http://127.0.0.1:4320/?paper=2024 | [ ] | Code R3, 200 questions. Options labelled (a)-(d). Answers from the PDF's inline key; none unclear. Many figures are photos of the printed booklet and keep its faint blue background and serial-number print. |
| `2024-re` | http://127.0.0.1:4320/?paper=2024-re | [ ] | Re-NEET, code C1, 200 questions. Answers from the PDF's inline key; none unclear. |
| `2025` | http://127.0.0.1:4320/?paper=2025 | [ ] | 180 questions. Options labelled (a)-(d). Answers from the PDF's inline key; none unclear. Q147 and Q165 mix (a)-(d) and (3)/(4) labels in the source; check the option text. |
| `2026` | http://127.0.0.1:4320/?paper=2026 | [ ] | Code 11, 180 questions. Answers from the PDF's inline key. Q43 (key prints "2*" and says the wording is off) held without an answer. Q58: key gives "3 or 4", both accepted. |
| `2026-re` | http://127.0.0.1:4320/?paper=2026-re | [ ] | Re-NEET, booklet 50. Image-only PDF: pages rebuilt without the watermark, adverts and printed answers; text read by OCR, nothing pre-approved; check every line against the crop. Answers from NTA's provisional key (booklet 50); all 180 match the answers printed in the PDF. Q26 dropped in the key; Q38 accepts 2 or 3. |

## How many are left

Run this in the `website` folder to see how many questions are still left in each paper:

```
python3 -c "import json,glob,os;[print(f'{os.path.basename(f)[:-5]:14} left: {sum(1 for q in json.load(open(f))[\"questions\"].values() if q[\"status\"]!=\"image\" and not q.get(\"reviewed\"))}') for f in sorted(glob.glob('data/text/*.json'))]"
```
