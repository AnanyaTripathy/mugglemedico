"""Answer keys that are not printed next to the questions.

A key is described in a paper's options in scripts/sources.json:

    {"type": "pairs", "page": 38}
        on that page of the paper itself, "17) 3" style entries

    {"type": "table", "pdf": "key.pdf"}
        a separate PDF with "Que. No. / Ans." columns side by side

    {"type": "table", "pdf": "key.pdf", "page": 4}
        the same, but only that page (a key PDF with one page per booklet code)
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

import pymupdf

from .base import Answer

SOURCE_DIR = Path(__file__).resolve().parent.parent.parent / "source-papers"
ROW_TOLERANCE = 3


def _pairs(doc: pymupdf.Document, spec: dict):
    answers: dict[int, Answer] = {}
    problems: list[str] = []
    text = doc[spec["page"] - 1].get_text("text")
    for number, option in re.findall(r"(\d{1,3})\)\s*([1-4])\b", text):
        if int(number) in answers:
            problems.append(f"key lists Q{number} twice")
        answers[int(number)] = int(option)
    return answers, problems


def _table(spec: dict):
    answers: dict[int, Answer] = {}
    problems: list[str] = []
    path = SOURCE_DIR / spec["pdf"]
    if not path.exists():
        return answers, [f"key file not found: {spec['pdf']}"]
    doc = pymupdf.open(path)
    pages = [doc[spec["page"] - 1]] if "page" in spec else doc
    for page in pages:
        rows = defaultdict(list)
        for x0, y0, _, y1, text, *_ in page.get_text("words"):
            center = (y0 + y1) / 2
            for key in rows:
                if abs(key - center) <= ROW_TOLERANCE:
                    rows[key].append((x0, text))
                    break
            else:
                rows[center].append((x0, text))
        for _, cells in sorted(rows.items()):
            values = []
            for _, text in sorted(cells):
                # "2, 3" (more than one answer accepted) comes as two words
                if values and values[-1].endswith(","):
                    values[-1] += text
                else:
                    values.append(text)
            # a data row is only numbers: question, answer, question, answer...
            # an answer may also be several options ("2,3") or "Drop"
            if len(values) < 2 or len(values) % 2 or not all(
                re.fullmatch(r"\d{1,3}", value) for value in values[0::2]
            ) or not all(
                re.fullmatch(r"\d{1,3}|[1-4](?:,[1-4])+|Drop", value)
                for value in values[1::2]
            ):
                continue
            for number, option in zip(values[0::2], values[1::2]):
                if option == "Drop":
                    # needs a reason in overrides.json to be accepted
                    problems.append(f"Q{int(number)}: dropped in the key")
                    answers[int(number)] = None
                    continue
                if "," in option:
                    if int(number) in answers:
                        problems.append(f"key lists Q{number} twice")
                    answers[int(number)] = sorted({int(v) for v in option.split(",")})
                    continue
                if int(option) not in (1, 2, 3, 4):
                    problems.append(f"key: Q{number} has answer '{option}'")
                    answers[int(number)] = None
                    continue
                if int(number) in answers:
                    problems.append(f"key lists Q{number} twice")
                answers[int(number)] = int(option)
    return answers, problems


def read(spec: dict, doc: pymupdf.Document):
    if spec["type"] == "pairs":
        return _pairs(doc, spec)
    if spec["type"] == "table":
        return _table(spec)
    return {}, [f"unknown key type '{spec['type']}'"]
