"""Shared types for paper parsers.

A parser reads one PDF layout and returns, for every question, the page
regions that make up the question, plus the answer key. Rendering, trimming
and file output are the same for every layout and live in crop_paper.py.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pymupdf
from PIL import Image

# pixels darker than this count as ink
INK_THRESHOLD = 235

Answer = int | list[int] | None


@dataclass
class Piece:
    """One rectangular part of a question, in PDF points on one page.

    masks are areas inside rect that are painted white, for text of the
    previous question that sits beside a figure of this one.

    text_left is the x (points) where the question text starts, for layouts
    that print the number in a gutter left of it; None otherwise."""

    page: int
    rect: pymupdf.Rect
    masks: list[pymupdf.Rect] = field(default_factory=list)
    text_left: float | None = None


@dataclass
class ParsedQuestion:
    number: int
    pieces: list[Piece] = field(default_factory=list)


@dataclass
class ParseResult:
    questions: list[ParsedQuestion]
    answers: dict[int, Answer]
    notes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class PageRaster:
    """Renders pages once and answers "where is the ink" questions."""

    def __init__(self, doc: pymupdf.Document, scale: float):
        self.doc = doc
        self.scale = scale
        self._rgb: dict[int, Image.Image] = {}
        self._gray: dict[int, Image.Image] = {}

    def rgb(self, page: int) -> Image.Image:
        if page not in self._rgb:
            matrix = pymupdf.Matrix(self.scale, self.scale)
            pix = self.doc[page].get_pixmap(matrix=matrix, alpha=False)
            self._rgb[page] = Image.frombytes(
                "RGB", (pix.width, pix.height), pix.samples
            )
        return self._rgb[page]

    def gray(self, page: int) -> Image.Image:
        if page not in self._gray:
            self._gray[page] = self.rgb(page).convert("L")
        return self._gray[page]

    def to_px(self, value: float) -> int:
        return int(round(value * self.scale))

    def px_box(self, page: int, rect: pymupdf.Rect) -> tuple[int, int, int, int]:
        image = self.gray(page)
        x0 = max(0, self.to_px(rect.x0))
        y0 = max(0, self.to_px(rect.y0))
        x1 = min(image.width, self.to_px(rect.x1))
        y1 = min(image.height, self.to_px(rect.y1))
        return x0, y0, x1, y1

    def row_ink(self, page: int, x0: float, x1: float) -> list[bool]:
        """For each pixel row of the page: is there ink between x0 and x1?"""
        image = self.gray(page)
        left = max(0, self.to_px(x0))
        right = min(image.width, self.to_px(x1))
        strip = image.crop((left, 0, right, image.height))
        width = strip.width
        data = strip.tobytes()
        return [
            min(data[row * width : (row + 1) * width]) < INK_THRESHOLD
            for row in range(strip.height)
        ]

    def row_counts(self, page: int, x0: float, x1: float) -> list[int]:
        """For each pixel row of the page: how many ink pixels between x0 and x1."""
        image = self.gray(page)
        left = max(0, self.to_px(x0))
        right = min(image.width, self.to_px(x1))
        strip = image.crop((left, 0, right, image.height))
        width = strip.width
        data = strip.tobytes()
        return [
            sum(1 for value in data[row * width : (row + 1) * width] if value < INK_THRESHOLD)
            for row in range(strip.height)
        ]

    def ink_box(
        self, page: int, rect: pymupdf.Rect, masks=()
    ) -> tuple[int, int, int, int] | None:
        """Tight pixel box around the ink inside rect, or None if it is blank."""
        box = self.px_box(page, rect)
        if box[2] <= box[0] or box[3] <= box[1]:
            return None
        region = self.gray(page).crop(box)
        for mask in masks:
            mx0, my0, mx1, my1 = self.px_box(page, mask)
            region.paste(
                255,
                (
                    max(0, mx0 - box[0]),
                    max(0, my0 - box[1]),
                    max(0, min(region.width, mx1 - box[0])),
                    max(0, min(region.height, my1 - box[1])),
                ),
            )
        mask = region.point(lambda value: 255 if value < INK_THRESHOLD else 0)
        found = mask.getbbox()
        if not found:
            return None
        return (
            box[0] + found[0],
            box[1] + found[1],
            box[0] + found[2],
            box[1] + found[3],
        )
