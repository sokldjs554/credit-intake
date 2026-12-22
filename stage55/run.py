"""Compare policies on identical page features. Never ingest gold boundaries into inference."""

import json, sys
from pathlib import Path

import numpy as np


from stage53.run import model, verified, features, render, read, signature, guard
from stage53.revised import refine as baseline

from stage53.marks import degraded
from stage54.evidence import refine
from stage54.run import footers
from .context import refine as update
from audit55 import spec, previous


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
    return dict(
        before=before, middle=after, after=update(text, bottom, after), extra_ocr_pages=len(bottom)
    )


def run(c22, c25, weights, past, old, new, out, mode):
    index, heads, _ = model(c22, c25, weights, past)
    new.mkdir(exist_ok=True, parents=True)
    sources = [("dev", previous())] if mode == "dev" else [("new", spec())]
    with out.open("x") as f:
        for group, s in sources:
            cache = new if group == "new" else old
            for i, g in enumerate(s["packets"], 1):
                pdf = verified(s, g, cache)[0]
                kinds = {"original": pdf}
                if mode == "test":
                    kinds["reordered"] = verified(s, g[1:] + g[:1], cache)[0]
                    kinds["jpeg"] = degraded(pdf, 5500 + i)[0]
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
