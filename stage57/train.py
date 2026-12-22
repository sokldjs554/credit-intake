"""Matched training inputs for the four historical host folds and the 134-document setup."""

from pathlib import Path
from urllib.parse import urlparse
from collections import Counter
import hashlib, json, random
import torch
import numpy as np
from stage56.model import fit, forward
from stage56.cross import first, PLAN, corpus, hold, prior54, prior55, fold, read_packet
from .layout import pages, pair


def documents(root, cross=False):
    torch.set_num_threads(1)
    sets = [
        (52, first(), 0),
        (52, json.loads(PLAN.with_name("second.json").read_bytes()), 0),
        (53, corpus(), 0),
        (53, hold(), 0),
    ]
    if cross:
        sets.extend([(54, prior54(), 0), (55, prior55(), 1)])
    data = {}
    for n, s, skip in sets:
        for g in s["packets"][skip:]:
            b, ims = read_packet(s, g, root / str(n))
            pp = pages(b, ims)
            i = 0
            for k in g:
                d = s["docs"][k]
                if d["sha256"] in data:
                    raise ValueError("duplicate document")
                data[d["sha256"]] = (
                    urlparse(d["url"]).hostname,
                    pp[i : i + d["pages"]],
                )
                i += d["pages"]
            if i != len(pp):
                raise ValueError("alignment")
    return data


def train(docs):
    torch.set_num_threads(1)
    rng = random.Random(560)
    samples = []
    for i, (host, p) in enumerate(docs):
        for a, b in zip(p, p[1:]):
            samples.append((a, b, 0, host))
        for near in (True, False):
            pool = [
                j for j, (h, _) in enumerate(docs) if i != j and (host == h) == near
            ]
            for j in rng.sample(pool, min(7, len(pool))):
                samples.append((p[-1], docs[j][1][0], 1 if near else 2, host))
    x = np.stack([pair(a, b) for a, b, _, _ in samples])
    labels = [int(k > 0) for _, _, k, _ in samples]
    count = Counter((k, h) for _, _, k, h in samples)
    denom = [sum(n**0.5 for (t, _), n in count.items() if k == t) for k in range(3)]
    weights = [
        (0.64, 0.29, 0.07)[k] / (count[k, h] ** 0.5 * denom[k])
        for _, _, k, h in samples
    ]
    if abs(sum(weights) - 1) > 1e-5 or not np.isfinite(x).all():
        raise ValueError("training inputs")
    bundle = []
    log = dict(docs=len(docs), shape=list(x.shape), models=[])
    for seed in [56, 156, 256]:
        net, loss = fit(x, labels, weights, seed)
        bundle.append(net)
        digest = hashlib.sha256()
        for t in (net[0], net[1], *net[2].parameters()):
            digest.update(t.detach().numpy().tobytes())
        log["models"].append(dict(seed=seed, loss=loss, digest=digest.hexdigest()))
    return bundle, log


def predict(bundle, p):
    if not p:
        raise ValueError("empty")
    if len(p) == 1:
        return []
    return forward(
        bundle, torch.from_numpy(np.stack([pair(a, b) for a, b in zip(p, p[1:])]))
    )
