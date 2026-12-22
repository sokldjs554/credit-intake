"""Extra diagnostic only. Simulated nonsemantic mark noise, never customer writing."""

import sys, json, random
from io import BytesIO
from pathlib import Path
import fitz
from PIL import Image, ImageDraw
from .run import corpus, model, verified, inspect


def degraded(pdf, seed):
    # One common compressed scan for both conditions. No name, amount, date or signature.
    rng = random.Random(seed)
    with fitz.open(stream=pdf, filetype="pdf") as src, fitz.open() as clean, fitz.open() as marked:
        for page in src:
            rect = page.rect
            scale = min(960 / rect.width, 1400 / rect.height)
            bmp = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csGRAY)
            im = Image.frombytes("L", (bmp.width, bmp.height), bmp.samples)
            for doc in (clean, marked):
                if doc is marked:
                    draw = ImageDraw.Draw(im)
                    for _ in range(12):
                        x, y = rng.randint(70, im.width - 95), rng.randint(95, im.height - 65)
                        for j in range(6):
                            a = x + j * 10
                            draw.line(
                                (a, y, a + 4, y + rng.randint(5, 12), a + 8, y - rng.randint(0, 6)),
                                fill=42,
                                width=2,
                            )
                buf = BytesIO()
                im.save(buf, format="JPEG", quality=65)
                doc.new_page(width=rect.width, height=rect.height).insert_image(
                    rect, stream=buf.getvalue()
                )
        return clean.tobytes(), marked.tobytes()


def run(c22, c25, weights, past, cache, out):
    index, heads, _ = model(c22, c25, weights, past)
    d = corpus()
    with out.open("x") as log:
        for i, g in enumerate(d["packets"], 1):
            data = verified(d, g, cache)[0]
            for variant, b in zip(("jpeg", "marks"), degraded(data, 5300 + i)):
                print(
                    json.dumps(dict(packet=i, variant=variant, **inspect(index, heads, b))),
                    file=log,
                    flush=True,
                )
            print("processed", i, flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
