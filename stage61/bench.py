"""Share the frozen model pass. Time both downstream paths, including their own OCR."""

import time, json, torch, sys
from pathlib import Path
from stage53.marks import degraded
from stage59.data import packet
from stage59 import bench
from stage60 import policy as previous
from stage60.reading import reread
from .reading import selective
from .policy import observe, decide
from audit61 import jobs


def infer(pdf, index, heads, models, new_first=False):
    t = time.perf_counter_ns()
    texts = []
    base = bench.original(pdf, index, heads, models, observe_text=texts.extend)
    obs = bench.extract(texts)
    rec = dict(base=base, obs=obs, after=bench.decide(base, obs))
    timing = dict(shared_ms=(time.perf_counter_ns() - t) / 1e6)
    for new in [True, False] if new_first else [False, True]:
        t = time.perf_counter_ns()
        if new:
            narrow = selective(pdf, texts)
            features = observe(texts, narrow)
            after = decide(rec, features)
        else:
            wide = reread(pdf, texts)
            old = previous.fields(texts, wide)
            before = previous.decide(rec, old)
        timing["new_ms" if new else "old_ms"] = (time.perf_counter_ns() - t) / 1e6
    if any(wide[i] != w for i, w in narrow.items()):
        raise ValueError("inconsistent OCR")
    return (
        dict(
            rec=rec,
            old=old,
            before=before,
            features=features,
            after=after,
            old_pages=len(wide),
            new_pages=len(narrow),
            full=observe(texts, wide),
        ),
        timing,
    )


def run(index, heads, models, devcache, cache, out):
    torch.set_num_threads(1)
    out.mkdir(exist_ok=True, parents=True)
    with (out / "predictions.jsonl").open("x") as f, (out / "timing.jsonl").open(
        "x"
    ) as t:
        for v, s, i, g in jobs():
            pdf = packet(s, g, devcache if v.startswith("dev") else cache)
            if "jpeg" in v:
                pdf = degraded(pdf, 6000 + i)[0]
            result, timing = infer(
                pdf, index, heads, models, bool(i % 2) ^ ("repeat" in v)
            )
            for stream, r in ((f, result), (t, timing)):
                print(
                    json.dumps(dict(variant=v, packet=i, **r)), file=stream, flush=True
                )
            print(v, i, flush=True)


if __name__ == "__main__":
    a, b, c, d, root, old, cache, out = map(Path, sys.argv[1:])
    index, heads, _ = bench.model(a, b, c, d)
    run(
        index,
        heads,
        [bench.load(root, "m" + n) for n in ("56", "57", "58")],
        old,
        cache,
        out,
    )
