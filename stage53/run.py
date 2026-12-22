"""Frozen comparison and authorized local replay. Do not write text or page features."""

import json, sys
from pathlib import Path
import numpy as np
from stage52.prepare import training
from stage52.data import merge, PLAN, sha, render, signature, plan as first
from stage52.read import read
from stage52.infer import fit, features
from stage52.guard import guard
from .context import predict


def model(c22, c25, weights, past):
    index, f, sizes, h, _ = training(c22, c25, weights, past)
    return index, fit(f, sizes), h


def inspect(index, heads, pdf, scan=False):
    if len(pdf) > 25 * 1024**2 or not pdf.startswith(b"%PDF-"):
        raise ValueError("invalid PDF")
    images = render(pdf)
    x = np.stack([signature(im) for im in images])
    f = features(index, images)
    scores = {k: heads[k].predict(f) for k in ("pair107", "pair143")}
    data = read(pdf)

    def decisions(t):
        return dict(before=guard(t, scores, x @ x.T), after=predict(t, scores, x @ x.T))

    result = decisions(data)
    if scan:
        result["scan"] = decisions([("", o) for _, o in data])
    return result


def corpus():
    raw = PLAN.parents[1].joinpath("53/plan.json").read_bytes()
    if sha(raw) != "38df0565f117e40ca13f5a364087fc94f756c4628ee4af0ac982a57fba25c03d":
        raise ValueError("unexpected manifest")
    return json.loads(raw)


def verified(s, g, cache):
    data = merge(g, s["docs"], cache)
    ims = render(data)
    if [sha(im.tobytes()) for im in ims] != [x for k in g for x in s["docs"][k]["pixels"]]:
        raise ValueError("merged image mismatch")
    return data, np.stack([signature(im) for im in ims])


def compare(c22, c25, weights, past, kb, new, out, mode):
    index, heads, h = model(c22, c25, weights, past)
    for folder in (kb, new):
        folder.mkdir(exist_ok=True, parents=True)
    old = [first(), json.loads(PLAN.with_name("second.json").read_bytes())]
    if mode == "dev":
        sets = [("kb", old[0], kb), ("second", old[1], kb)]
    else:
        history = [h]
        for d in old:
            history.extend(verified(d, g, kb)[1] for g in d["packets"])
        h = np.vstack(history)
        if len(h) != 573:
            raise ValueError("history size")
        sets = [("new", corpus(), new)]
    with out.open("x") as log:
        for name, d, folder in sets:
            for i, g in enumerate(d["packets"], 1):
                pdf, x = verified(d, g, folder)
                if mode != "dev":
                    offset = 0
                    for k in g:
                        end = offset + d["docs"][k]["pages"]
                        if (x[offset:end] @ h.T).max() >= 0.94:
                            raise ValueError("duplicate")
                        h = np.vstack([h, x[offset:end]])
                        offset = end
                row = inspect(index, heads, pdf, mode == "test")
                scan = row.pop("scan", None)

                def save(variant, r):
                    print(
                        json.dumps(dict(group=name, packet=i, variant=variant, **r)),
                        file=log,
                        flush=True,
                    )

                save("original", row)
                if mode == "test":
                    save("scan", scan)
                    save("reordered", inspect(index, heads, verified(d, g[1:] + g[:1], folder)[0]))
                print(name, i, flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 9 or sys.argv[8] not in ("test", "repeat", "dev"):
        raise SystemExit("ref22 ref25 weights past old52 new53 output test|repeat|dev")
    compare(*map(Path, sys.argv[1:8]), mode=sys.argv[8])
