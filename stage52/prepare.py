"""Cache for development only. No institution in the held-out set enters train()."""

from pathlib import Path
import sys
import torch
import numpy as np
from stage46.corpus import references, signature
from stage46.propose import Index
from stage51.data import development, held, previous, plan
from stage51.pair import features, PairHead


def training(c22, c25, weights, local):
    torch.set_num_threads(2)
    weights.mkdir(exist_ok=True, parents=True)
    local.mkdir(exist_ok=True, parents=True)
    refs = references(c22, c25)
    index = Index(weights, refs)
    old = list(development(local))
    docs = [ims for _, _, ims in refs.values()] + old
    h = previous(refs, old)
    later = [p for _, group in held(local, h) for p in group]
    base = len(docs)
    keys = np.vstack([index.keys, index.embed(sum(old, [])), index.embed(sum(later, []))])
    sizes = [len(p) for p in docs + later]
    pages = sum(docs + later, [])
    feats = features(index, pages, keys)
    hist = np.stack([signature(im) for im in pages])
    issuer = (
        ["foreign"] * 35 + ["kakao"] * 72 + [k[0] for group in plan()["packets"] for k in group]
    )
    assert base == 107 and len(sizes) == len(issuer) == 143
    return index, feats, np.asarray(sizes), hist, issuer


if __name__ == "__main__":
    _, (x, z, a), sizes, h, issuer = training(*map(Path, sys.argv[1:5]))
    np.savez(sys.argv[5], x=x, z=z, a=a, sizes=sizes, h=h, issuer=issuer)
