"""A single selective OCR and model pass per PDF. The new rules add no OCR."""

import sys, time, json
from pathlib import Path
from stage61 import policy as previous
from .policy import evidence, decide


def infer(pdf, index, heads, models):
    from stage59 import bench
    from stage61.reading import selective

    t0 = time.perf_counter_ns()
    texts = []
    base = bench.original(pdf, index, heads, models, observe_text=texts.extend)
    obs = bench.extract(texts)
    rec = dict(base=base, obs=obs, after=bench.decide(base, obs))
    wide = selective(pdf, texts)
    old = previous.observe(texts, wide)
    before = previous.decide(rec, old)
    t1 = time.perf_counter_ns()
    features = evidence(texts, wide)
    after = decide(before, features)
    t2 = time.perf_counter_ns()
    return dict(
        rec=rec,
        old=old,
        before=before,
        features=features,
        after=after,
        wide_pages=len(wide),
    ), dict(
        before_ms=(t1 - t0) / 1e6, extra_ms=(t2 - t1) / 1e6, after_ms=(t2 - t0) / 1e6
    )


def load(a, b, c, d, root):
    import torch
    from stage59 import bench

    torch.set_num_threads(1)
    index, heads, _ = bench.model(a, b, c, d)
    return index, heads, [bench.load(root, "m" + n) for n in ("56", "57", "58")]


def run(models, old, cache, out):
    from stage59.data import packet
    from stage53.marks import degraded
    from audit62 import jobs

    out.mkdir(exist_ok=True, parents=True)
    with (out / "predictions.jsonl").open("x") as f, (out / "timing.jsonl").open(
        "x"
    ) as t:
        for v, s, i, g in jobs():
            pdf = packet(s, g, old if v.startswith("dev") else cache)
            if v.endswith("jpeg"):
                pdf = degraded(pdf, 6000 + i)[0]
            r, c = infer(pdf, *models)
            for stream, record in [(f, r), (t, c)]:
                print(
                    json.dumps(dict(variant=v, packet=i, **record)),
                    file=stream,
                    flush=True,
                )
            print(v, i, flush=True)


if __name__ == "__main__":
    a, b, c, d, root, old, cache, out = map(Path, sys.argv[1:])
    run(load(a, b, c, d, root), old, cache, out)
