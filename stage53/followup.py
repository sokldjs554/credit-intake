import sys, json
from pathlib import Path
import numpy as np
from .run import model, verified, corpus, features, render, read, signature, sha, guard, predict
from .revised import refine
from audit53 import R


def hold():
    raw = (R / "hold.json").read_bytes()
    if sha(raw) != "0391bfe3c0717e1c860d5b624149557326404adde3d178505cf0aa0f9950e6b4":
        raise ValueError("manifest")
    return json.loads(raw)


def infer(index, heads, pdf):
    images = render(pdf)
    f = features(index, images)
    scores = {k: heads[k].predict(f) for k in ("pair107", "pair143")}
    text = read(pdf)
    x = np.stack([signature(im) for im in images])
    sim = x @ x.T
    old = guard(text, scores, sim)
    return dict(
        before=old, initial=predict(text, scores, sim), after=refine(text, scores, sim, old)
    )


def run(c22, c25, weights, past, cache, out, mode):
    index, heads, _ = model(c22, c25, weights, past)
    s = hold() if mode == "hold" else corpus()
    cache.mkdir(exist_ok=True, parents=True)
    with out.open("x") as log:
        for i, g in enumerate(s["packets"], 1):
            for variant, group in [("original", g), ("reordered", g[1:] + g[:1])][
                : 2 if mode == "hold" else 1
            ]:
                data = verified(s, group, cache)[0]
                print(
                    json.dumps(dict(packet=i, variant=variant, **infer(index, heads, data))),
                    file=log,
                    flush=True,
                )
            print(i, flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 8 or sys.argv[7] not in ("hold", "dev"):
        raise SystemExit("ref22 ref25 weights past cache out hold|dev")
    run(*map(Path, sys.argv[1:7]), sys.argv[7])
