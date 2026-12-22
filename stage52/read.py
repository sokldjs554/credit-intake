"""Extract page content only. No file / page tree metadata reaches the model."""

from concurrent.futures import ThreadPoolExecutor
import os, subprocess
import fitz


def ocr(image):
    return subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "kor+eng", "--psm", "6"],
        input=image,
        capture_output=True,
        timeout=30,
        check=True,
        env=dict(os.environ, OMP_THREAD_LIMIT="1"),
    ).stdout.decode()


def read(pdf):
    bands = []
    native = []
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        if doc.needs_pass or not 1 <= len(doc) <= 20:
            raise ValueError("unsupported packet")
        for p in doc:
            rect = p.rect
            top = fitz.Rect(0, 0, rect.width, rect.height * 0.155)
            scale = min(1320 / rect.width, 370 / top.height)
            bands.append(
                p.get_pixmap(
                    matrix=fitz.Matrix(scale, scale), clip=top, colorspace=fitz.csGRAY
                ).tobytes("png")
            )
            native.append(p.get_text(sort=True))
    with ThreadPoolExecutor(3) as pool:
        return list(zip(native, pool.map(ocr, bands), strict=True))
