from stage46.corpus import render
from stage51.pair import features, PairHead
from .read import read
from .continuity import segment, describe


def fit(feats, sizes):
    return {
        "pair" + str(n): PairHead(tuple(f[: sum(sizes[:n])] for f in feats), sizes[:n], 15)
        for n in (71, 107, 143)
    }


def classify(scores, text):
    return segment([describe(*t) for t in text], scores)


def infer(index, heads, pdf):
    feats = features(index, render(pdf))
    scores = {k: h.predict(feats) for k, h in heads.items()}
    text = read(pdf)
    decisions = classify(scores["pair143"], text)
    scan = classify(scores["pair143"], [("", o) for n, o in text])
    return dict(scores=scores, context=decisions, ocr_only=scan)


def ranges(votes):
    starts = [1] + [i for i, v in enumerate(votes, 2) if v]
    return [[a, b - 1] for a, b in zip(starts, starts[1:] + [len(votes) + 2])]
