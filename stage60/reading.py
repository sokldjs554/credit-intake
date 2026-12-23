"""Specialist second view for PDFs with little usable Korean text."""

from concurrent.futures import ThreadPoolExecutor
import fitz
from stage52.read import ocr
from .policy import is_scan


def reread(pdf, texts, *, select=None):
    bands = {}
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        if doc.needs_pass or len(doc) != len(texts) or not 1 <= len(doc) <= 20:
            raise ValueError("page count")
        for i, (native, short) in enumerate(texts):
            if not is_scan(native) or (
                select is not None and not select(native, short)
            ):
                continue
            p = doc[i]
            area = fitz.Rect(0, 0, p.rect.width, p.rect.height * 0.27)
            zoom = min(1080 / area.width, 480 / area.height, 1.8)
            bands[i] = p.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=area).tobytes(
                "png"
            )
    with ThreadPoolExecutor(3) as pool:
        return dict(zip(bands, pool.map(ocr, bands.values()), strict=True))
