"""Second pass through the actual local review interface, without the answer sheet in review()."""

import json, sys
from pathlib import Path
from .prepare import training
from .infer import fit
from .review import review
from .data import plan, merge


def repeat(c22, c25, weights, past, cache, out):
    index, feats, sizes, _, _ = training(c22, c25, weights, past)
    heads = fit(feats, sizes)
    spec = plan()
    cache.mkdir(parents=True, exist_ok=True)
    with out.open("x") as stream:
        for i, g in enumerate(spec["packets"], 1):
            packet = merge(g, spec["docs"], cache)
            row = review(index, heads, packet)
            print(json.dumps(dict(packet=i, **row)), file=stream, flush=True)
            print("repeat", i, flush=True)


if __name__ == "__main__":
    repeat(*map(Path, sys.argv[1:]))
