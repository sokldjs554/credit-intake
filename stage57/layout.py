"""Visible type size, line alignment, color and page numbering. No embedded resource IDs."""

from collections import Counter
from dataclasses import dataclass
import re

import fitz
import numpy as np
from stage52.continuity import norm
from stage56.model import describe, features


@dataclass
class Layout:
    page: object
    hist: list
    top: list
    folio: int
    first: str


def layout(page, im, text=None):
    base = describe(im, page.get_text(sort=True) if text is None else text)
    w, h = page.rect.width, page.rect.height
    hist = [Counter() for _ in range(6)]
    positions = []
    numbers = []
    for block in page.get_text(
        "dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES
    )["blocks"]:
        for line in block.get("lines", []):
            x, y, r, b = line["bbox"]
            text = norm("".join(s["text"] for s in line["spans"]))
            if not text or x >= w or y >= h or r < 0 or b < 0:
                continue
            if y / h > 0.88:
                m = re.fullmatch(r"[-–—(\[]?(\d{1,2})[-–—)\]]?", text)
                if m:
                    numbers.append(int(m[1]))
            hist[0][round(x / w * 100)] += 1
            hist[1][round(r / w * 100)] += 1
            for s in line["spans"]:
                n = len(s["text"].strip())
                if not n:
                    continue
                z = round(s["size"] * 5) / 5
                hist[2][z] += n
                hist[3][s["color"]] += n
                hist[4][(z, s["color"], s["flags"])] += n
                hist[5][(round(s["ascender"], 2), round(s["descender"], 2))] += n
                positions.append((y / h, z, n, text))
    upper = [t for t in positions if t[0] < 0.24]
    high = max((t[1] for t in upper), default=0)
    normal = hist[2].most_common(1)[0][0] if hist[2] else 0
    top = [
        min((t[0] for t in positions), default=0),
        max((t[0] for t in positions), default=0),
        high / max(1, normal),
        high,
        normal,
        len(positions) ** 0.5,
        len(hist[2]),
        len(hist[3]),
        w / h,
    ]
    first = "".join(dict.fromkeys(t[3] for t in sorted(upper)))[:200]
    return Layout(base, hist, top, numbers[-1] if numbers else 0, first)


def pages(pdf, images):
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        return [layout(p, im) for p, im in zip(doc, images, strict=True)]


def common(a, b):
    x, y = sum(a.values()), sum(b.values())
    return sum(min(a[t] / x, b[t] / y) for t in a.keys() & b.keys())


def pair(a, b):
    x, y = a.page, b.page
    same = [common(i, j) for i, j in zip(a.hist, b.hist)]
    rhs = b.first[:50]
    cues = [
        bool(a.folio and b.folio == a.folio + 1),
        b.folio == 1,
        b.folio > 1,
        bool(re.match(r"^.{0,4}(?:별표|부록|붙임|별첨|첨부|뒷면)", rhs)),
        bool(re.search("제1조|신청서|청구서|약정서|동의서|약관", rhs)),
        bool(re.search("개정|신구조문|변경대비|시행일", rhs)),
        bool(re.search("고객용|보관용|교부용|유의사항", rhs)),
        bool(re.search("^.{0,3}제([2-9]|[1-9]\\d)조", rhs)),
    ]
    return np.r_[
        features(x, y), same, np.abs(np.subtract(a.top, b.top)), a.top[:2], b.top, cues
    ].astype("float32")
