"""Reproduce the pair sweep on the old 36-form development set."""

from pathlib import Path
import sys
import numpy as np
import torch
from stage46.propose import Index
from stage46.corpus import references
from .data import development
from .pair import features, PairHead


def run(c22, c25, weights, cache):
    torch.set_num_threads(2)
    refs = references(c22, c25)
    dev = list(development(cache))
    index = Index(weights, refs)
    docs = [p for _, _, p in refs.values()] + dev
    sizes = np.array([len(d) for d in docs])
    n = len(index.keys)
    x, z, a = features(index, sum(docs, []), np.vstack([index.keys, index.embed(sum(dev, []))]))
    d = dict(x=x, z=z, a=a)
    for k in (0, 5, 15):
        model = PairHead(tuple(d[h][:n] for h in ["x", "z", "a"]), sizes[:71], k)
        idx = n
        groups = []
        for i in range(71, len(sizes), 3):
            ss = sizes[i : i + 3]
            f = tuple(d[h][idx : idx + sum(ss)] for h in ["x", "z", "a"])
            gold = [int(j == 0) for length in ss for j in range(length)][1:]
            groups.append((model.predict(f), gold))
            idx += sum(ss)
        for threshold in (0.4, 0.5, 0.6):
            c = np.array(
                [
                    [
                        sum(int(p >= threshold) * v for p, v in zip(prob, gold)),
                        sum(p >= threshold for p in prob),
                        int(gold == [int(p >= threshold) for p in prob]),
                    ]
                    for prob, gold in groups
                ]
            ).sum(0)
            print(k, threshold, "TP FP FN exact", c[0], c[1] - c[0], 24 - c[0], c[2])


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
