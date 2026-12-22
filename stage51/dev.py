import torch
from pathlib import Path
import sys
from .data import development
from stage46.corpus import references
from .learn import train


def dev(cache22, cache25, weights, cache):
    torch.set_num_threads(2)
    refs = references(cache22, cache25)
    index, head = train(weights, refs, [])
    docs = list(development(cache))
    for method in range(2):
        counts = []
        predictions = []
        for j in range(0, len(docs), 3):
            group = docs[j : j + 3]
            pages = sum(group, [])
            vals = head.predict(index, pages)[method][1:]
            gold = [int(i == 0) for d in group for i, _ in enumerate(d)][1:]
            predictions.append((vals, gold))
        for t in [0.4, 0.5, 0.6]:
            tp = fp = fn = exact = 0
            for vals, gold in predictions:
                votes = [int(p >= t) for p in vals]
                exact += int(votes == gold)
                tp += sum(a * b for a, b in zip(votes, gold))
                fp += sum(votes) - sum(a * b for a, b in zip(votes, gold))
                fn += sum(gold) - sum(a * b for a, b in zip(votes, gold))
            print("method", method, "threshold", t, "TP FP FN exact", tp, fp, fn, exact, flush=True)


if __name__ == "__main__":
    dev(*map(Path, sys.argv[1:]))
