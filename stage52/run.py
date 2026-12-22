"""Replay using merged PDFs. The scorer runs separately."""

import sys, json
from pathlib import Path
from time import perf_counter
import numpy as np
from .prepare import training
from .data import plan, merge, verify
from .infer import fit, infer
from stage51.data import plan as prior


def run(c22, c25, weights, past, cache, out, dev=False):
    index, feats, sizes, h, _ = training(c22, c25, weights, past)
    heads = fit(feats, sizes)
    spec = prior() if dev else plan()
    cache.mkdir(exist_ok=True, parents=True)
    pixels = [p for d in spec["docs"].values() for p in d["pixels"]]
    assert len(set(pixels)) == len(pixels)
    with out.open("x") as stream:
        for i, group in enumerate(spec["packets"], 1):
            for shift in range(1 if dev else 2):
                g = group[shift:] + group[:shift]
                pdf = merge(g, spec["docs"], past if dev else cache)
                checks = {}
                if not dev:
                    peak, v = verify(pdf, g, spec["docs"], h)
                    checks = dict(
                        max_history=peak, similar_pairs=int(np.triu(v @ v.T >= 0.94, 1).sum())
                    )
                t = perf_counter()
                result = infer(index, heads, pdf)
                print(
                    json.dumps(
                        dict(
                            packet=i,
                            shift=shift,
                            seconds=round(perf_counter() - t, 4),
                            **checks,
                            **result
                        )
                    ),
                    file=stream,
                    flush=True,
                )
                print("finished", i, shift, flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:7]), dev=sys.argv[7:] == ["--dev"])
