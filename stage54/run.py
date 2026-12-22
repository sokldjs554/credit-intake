"""Compare policies on identical page features. Never ingest gold boundaries into inference."""

import json, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import fitz
from stage52.read import ocr
from stage53.run import model, verified, corpus, features, render, read, signature, guard
from stage53.revised import refine as baseline
from stage53.followup import hold
from stage53.marks import degraded
from .evidence import refine
from audit54 import spec


def footers(pdf, text):
    images = {}
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        for i, (native, _) in enumerate(text):
            if sum("가" <= c <= "힣" for c in native) >= 5:
                continue
            p = doc[i]
            box = p.rect
            strip = fitz.Rect(0, box.height * 0.92, box.width, box.height)
            scale = min(1450 / box.width, 220 / strip.height)
            images[i] = p.get_pixmap(
                matrix=fitz.Matrix(scale, scale), clip=strip, colorspace=fitz.csGRAY
            ).tobytes("png")
    with ThreadPoolExecutor(3) as pool:
        return dict(zip(images, pool.map(ocr, images.values()), strict=True))


def infer(index, heads, pdf):
    if not pdf.startswith(b"%PDF-") or len(pdf) > 25 * 1024**2:
        raise ValueError("invalid pdf")
    text = read(pdf)
    ims = render(pdf)
    if len(ims) != len(text):
        raise ValueError("renderer disagreement")
    f = features(index, ims)
    scores = {k: heads[k].predict(f) for k in ("pair107", "pair143")}
    x = np.stack([signature(im) for im in ims])
    sim = x @ x.T
    old = guard(text, scores, sim)
    before = baseline(text, scores, sim, old)
    bottom = footers(pdf, text)
    after = refine([(n, h, bottom.get(i, "")) for i, (n, h) in enumerate(text)], before)
    return dict(before=before, after=after, extra_ocr_pages=len(bottom))


def run(c22, c25, weights, past, old, new, out, mode):
    index, heads, _ = model(c22, c25, weights, past)
    new.mkdir(exist_ok=True, parents=True)
    sources = [("dev", corpus()), ("dev2", hold())] if mode == "dev" else [("new", spec())]
    with out.open("x") as f:
        for group, s in sources:
            cache = new if group == "new" else old
            for i, g in enumerate(s["packets"], 1):
                pdf = verified(s, g, cache)[0]
                kinds = {"original": pdf}
                if mode == "test":
                    kinds["reordered"] = verified(s, g[1:] + g[:1], cache)[0]
                    kinds["jpeg"] = degraded(pdf, 5400 + i)[0]
                for variant, b in kinds.items():
                    print(
                        json.dumps(
                            dict(group=group, packet=i, variant=variant, **infer(index, heads, b))
                        ),
                        file=f,
                        flush=True,
                    )
                    print(group, i, variant, flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 9 or sys.argv[-1] not in ("dev", "test", "repeat"):
        raise SystemExit("ref22 ref25 weights past cache53 cache54 out dev|test|repeat")
    run(*map(Path, sys.argv[1:-1]), sys.argv[-1])
