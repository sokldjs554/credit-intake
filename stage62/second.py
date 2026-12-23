"""Post-A extension. Reuse the locked first pass and isolate extra cost."""

import time, sys, json
from pathlib import Path
from .refine import roles, refine


def apply(pdf, r):
    import fitz

    with fitz.open(stream=pdf, filetype="pdf") as doc:
        evidence = roles([p.get_text(sort=True) for p in doc])
    return evidence, refine(r, evidence)


def infer(pdf, *models):
    from .bench import infer as first

    r, t = first(pdf, *models)
    start = time.perf_counter_ns()
    r["roles"], r["final"] = apply(pdf, r)
    t["added_ms"] = (time.perf_counter_ns() - start) / 1e6
    t["final_ms"] = t["after_ms"] + t["added_ms"]
    return r, t


if __name__ == "__main__":
    from .bench import load
    from audit62b import jobs
    from stage59.data import packet
    from stage53.marks import degraded

    a, b, c, d, root, cache, out = map(Path, sys.argv[1:])
    models = load(a, b, c, d, root)
    out.mkdir(exist_ok=True, parents=True)
    with (out / "predictions.jsonl").open("x") as f, (out / "timing.jsonl").open(
        "x"
    ) as t:
        for v, s, i, g in jobs():
            pdf = packet(s, g, cache)
            if v == "jpeg":
                pdf = degraded(pdf, 6000 + i)[0]
            r, c = infer(pdf, *models)
            for stream, record in [(f, r), (t, c)]:
                print(
                    json.dumps(dict(variant=v, packet=i, **record)),
                    file=stream,
                    flush=True,
                )
            print(v, i, flush=True)
