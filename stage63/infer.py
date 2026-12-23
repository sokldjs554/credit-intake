"""Reuse text from the single original PDF pass for all four policies."""
from pathlib import Path
import argparse
import json
from time import perf_counter_ns

from stage62.bench import load
from stage62.refine import roles, refine
from .policy import features, decide


def infer(pdf, *models):
    from stage59 import bench
    from stage61 import policy
    from stage61.reading import selective
    from stage62 import policy as first

    start = perf_counter_ns()
    texts = []
    base = bench.original(pdf, *models, observe_text=texts.extend)
    obs = bench.extract(texts)
    rec = dict(base=base, obs=obs, after=bench.decide(base, obs))
    wide = selective(pdf, texts)
    old = policy.observe(texts, wide)
    before = policy.decide(rec, old)
    flags = first.evidence(texts, wide)
    result = dict(rec=rec, old=old, before=before, features=flags,
                  after=first.decide(before, flags), wide_pages=len(wide))
    shared = perf_counter_ns()
    extra = roles([n for n, _ in texts])
    previous = refine(result, extra)
    new = features(texts, wide)
    final = decide(previous, before, new)
    end = perf_counter_ns()
    return dict(**result, roles=extra, final=previous, signals=new, proposed=final), dict(
        shared_ms=(shared-start)/1e6, post_ms=(end-shared)/1e6, total_ms=(end-start)/1e6)


def queue(r):
    for right, (base, prior, y) in enumerate(zip(
            r["before"], r["final"], r["proposed"], strict=True), 2):
        changed = y["split"] != prior["split"]
        hold = changed or y["review"] or base["split"] != y["split"]
        yield dict(left=right-1, right=right, base=base["split"], prior=prior["split"],
                   proposed=y["split"], reason=y["reason"], changed=int(changed),
                   review=int(hold), decision=None if hold else y["split"])


def setup(root):
    return load(*(root / k for k in ("ref22", "ref25", "weights", "past", "models58")))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("pdf", type=Path)
    p.add_argument("--root", type=Path, default=Path("local"))
    a = p.parse_args()
    if a.pdf.stat().st_size > 25 * 1024**2:
        raise ValueError("input size")
    result, ms = infer(a.pdf.read_bytes(), *setup(a.root))
    print(json.dumps(dict(automatic_registration=False, pages=result["rec"]["base"]["pages"],
                          pairs=list(queue(result)), timing=ms), indent=2))
