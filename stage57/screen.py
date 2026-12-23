"""Replay 1047-page overlap screen from original manifests without deployment data."""

import sys, json
from pathlib import Path
import numpy as np
from audit54 import spec as previous
from audit55 import spec as old
from audit56 import spec
from audit57 import spec as latest
from audit571 import spec as follow
from stage53.disjoint import check, training, first, PLAN, verified, corpus, hold


def run(c22, c25, weights, past, old52, old53, old54, old55, new, fresh, more):
    _, _, _, h, _ = training(c22, c25, weights, past)
    for p in (old52, old53, old54, old55, new, fresh, more):
        p.mkdir(parents=True, exist_ok=True)
    for d in (first(), json.loads(PLAN.with_name("second.json").read_bytes())):
        h = np.vstack([h] + [verified(d, g, old52)[1] for g in d["packets"]])
    for expected, s, cache in [
        (573, corpus(), old53),
        (740, hold(), old53),
        (809, previous(), old54),
        (897, old(), old55),
        (952, spec(), new),
        (1047, latest(), fresh),
        (1146, follow(), more),
    ]:
        if len(h) != expected:
            raise ValueError("wrong history count")
        h = check(s, cache, h)
        print(expected, len(h) - expected, flush=True)
    return h


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
