"""One live inference per packet. The predictor receives no labels or source metadata."""

from pathlib import Path
import time, json, sys, torch
from stage53.marks import degraded
from stage59 import bench
from stage59.data import packet
from audit59 import spec as dev, development as reg, validate
from audit60 import spec
from .policy import fields, decide
from .reading import reread


def infer(pdf, index, heads, models):
    t0 = time.perf_counter_ns()
    texts = []
    b = bench.original(pdf, index, heads, models, observe_text=texts.extend)
    obs = bench.extract(texts)
    rec = dict(base=b, obs=obs, after=bench.decide(b, obs))
    t1 = time.perf_counter_ns()
    wide = reread(pdf, texts)
    f = fields(texts, wide)
    y = decide(rec, f)
    t2 = time.perf_counter_ns()
    return dict(
        rec=rec, features=f, no_read=fields(texts, {}), after=y, ocr_pages=len(wide)
    ), dict(
        shared_ms=(t1 - t0) / 1e6, extra_ms=(t2 - t1) / 1e6, total_ms=(t2 - t0) / 1e6
    )


def run(index, heads, models, cache, out, old58=None, old59=None):
    torch.set_num_threads(1)
    out.mkdir(exist_ok=True, parents=True)
    validate(spec())
    if old58 is None:
        old58 = cache.parents[1] / "k58/files"
    if old59 is None:
        old59 = cache.parents[1] / "k59/files"
    jobs = [("dev", dev(), old59), ("reg", reg(), old58)] + [
        (v, spec(), cache) for v in ("original", "repeat", "reordered", "jpeg")
    ]
    with (out / "predictions.jsonl").open("x") as f, (out / "timing.jsonl").open(
        "x"
    ) as t:
        for variant, s, folder in jobs:
            for i, g in enumerate(s["packets"], 1):
                if variant == "reordered":
                    g = g[1:] + g[:1]
                pdf = packet(s, g, folder)
                if variant == "jpeg":
                    pdf = degraded(pdf, 6000 + i)[0]
                result, timing = infer(pdf, index, heads, models)
                for stream, r in ((f, result), (t, timing)):
                    print(
                        json.dumps(dict(variant=variant, packet=i, **r)),
                        file=stream,
                        flush=True,
                    )
                print(variant, i, flush=True)


if __name__ == "__main__":
    a, b, c, d, root, old58, old59, cache, out = map(Path, sys.argv[1:])
    index, heads, _ = bench.model(a, b, c, d)
    run(
        index,
        heads,
        [bench.load(root, "m" + n) for n in ("56", "57", "58")],
        cache,
        out,
        old58,
        old59,
    )
