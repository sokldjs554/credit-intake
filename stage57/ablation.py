"""Retrospective only. Match 57 training examples and remove one component at a time."""

from collections import Counter
from pathlib import Path
import torch, random, sys, json
import numpy as np
from stage56.model import fit, forward
from .train import documents, fold, pair
from audit56 import rows, R


def run(root, dest):
    data = documents(root, True)
    with dest.open("x") as out:
        for ref in rows(R / "cross.jsonl"):
            name = ref["group"]
            tr = [v for v in data.values() if fold(v[0]) != name]
            pp = [p for d in ref["documents"] for p in data[d["sha256"]][1]]
            rng = random.Random(560)
            samples = []
            for i, (host, ps) in enumerate(tr):
                samples.extend((a, b, 0, host) for a, b in zip(ps, ps[1:]))
                for near in (True, False):
                    pool = [
                        j
                        for j, (h, _) in enumerate(tr)
                        if i != j and (host == h) == near
                    ]
                    for j in rng.sample(pool, min(7, len(pool))):
                        samples.append((ps[-1], tr[j][1][0], 1 if near else 2, host))
            x = np.stack([pair(a, b) for a, b, _, _ in samples])
            z = np.stack([pair(a, b) for a, b in zip(pp, pp[1:])])
            y = [int(k > 0) for _, _, k, _ in samples]
            n = Counter((k, h) for _, _, k, h in samples)
            outrow = dict(group=name)
            for exponent in [0, 0.5]:
                total = [
                    sum(t ** (1 - exponent) for (c, _), t in n.items() if c == k)
                    for k in range(3)
                ]
                w = [
                    (0.64, 0.29, 0.07)[k] / (n[k, h] ** exponent * total[k])
                    for _, _, k, h in samples
                ]
                for width in [91, x.shape[1]]:
                    nets = [
                        fit(x[:, :width].copy(), y, w, seed)[0]
                        for seed in [56, 156, 256]
                    ]
                    q = forward(nets, torch.from_numpy(z[:, :width].copy()))
                    outrow[
                        ("layout" if width > 91 else "base")
                        + ("_balanced" if exponent else "_plain")
                    ] = q
            print(json.dumps(outrow), file=out, flush=True)
            print(name, flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
