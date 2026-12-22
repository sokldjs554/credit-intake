"""Replay 809-page overlap screen from original manifests without deployment data."""

import sys, json
from pathlib import Path
import numpy as np
from audit54 import spec
from stage53.disjoint import check, training, first, PLAN, verified, corpus, hold


def run(c22, c25, weights, past, old52, old53, new):
    _, _, _, h, _ = training(c22, c25, weights, past)
    for p in (old52, old53, new):
        p.mkdir(parents=True, exist_ok=True)
    for d in (first(), json.loads(PLAN.with_name("second.json").read_bytes())):
        h = np.vstack([h] + [verified(d, g, old52)[1] for g in d["packets"]])
    for expected, s, cache in [(573, corpus(), old53), (740, hold(), old53), (809, spec(), new)]:
        if len(h) != expected:
            raise ValueError("wrong history count")
        h = check(s, cache, h)
        print(expected, len(h) - expected, flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
