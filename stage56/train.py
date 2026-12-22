"""All feature fitting is restricted to the earlier 52/53 corpora."""

from pathlib import Path
from urllib.parse import urlparse
from collections import Counter
import random, hashlib, json, sys
import torch, fitz
import numpy as np
from stage53.run import verified, corpus, first, PLAN
from stage53.followup import hold
from .model import describe, features, fit, probabilities


def inputs(pdf, images):
    with fitz.open(stream=pdf, filetype="pdf") as f:
        if f.page_count != len(images):
            raise ValueError("renderer count")
        return [describe(im, p.get_text(sort=True)) for im, p in zip(images, f, strict=True)]


def read_packet(s, g, cache):
    from stage53.run import render

    cache.mkdir(exist_ok=True, parents=True)
    b = verified(s, g, cache)[0]
    return b, render(b)


def documents(c52, c53):
    torch.set_num_threads(1)
    docs = []
    seen = set()
    for cache, s in [
        (c52, first()),
        (c52, json.loads(PLAN.with_name("second.json").read_bytes())),
        (c53, corpus()),
        (c53, hold()),
    ]:
        for g in s["packets"]:
            b, ims = read_packet(s, g, cache)
            pair = [inputs(b, ims), [describe(im, "") for im in ims]]
            p = 0
            for k in g:
                d = s["docs"][k]
                if d["sha256"] in seen:
                    raise ValueError("repeated doc")
                seen.add(d["sha256"])
                n = d["pages"]
                docs.append((urlparse(d["url"]).hostname, [v[p : p + n] for v in pair]))
                p += n
    return docs


def fit_docs(docs):
    rng = random.Random(560)
    train = []

    def add(a, b, label, kind):
        for v in (0, 1):
            train.append((features(a[v], b[v]), label, kind, v))

    for i, (host, views) in enumerate(docs):
        for j in range(len(views[0]) - 1):
            add([a[j] for a in views], [a[j + 1] for a in views], 0, "inside")
        for near in (True, False):
            pool = [j for j, d in enumerate(docs) if i != j and (host == d[0]) == near]
            for j in rng.sample(pool, min(7, len(pool))):
                add(
                    [a[-1] for a in views],
                    [a[0] for a in docs[j][1]],
                    1,
                    "same_host" if near else "other_host",
                )
    counts = Counter(k for _, _, k, v in train if v == 0)
    w = {"inside": 0.65, "same_host": 0.25, "other_host": 0.10}
    weights = [w[k] * (0.72 if not v else 0.28) / counts[k] for _, _, k, v in train]
    x = np.stack([t[0] for t in train])
    y = [t[1] for t in train]
    if not np.isfinite(x).all() or abs(sum(weights) - 1) > 1e-5:
        raise ValueError("training data")
    bundle = []
    log = dict(
        pages=sum(len(a[0]) for _, a in docs),
        docs=len(docs),
        counts=counts,
        shape=list(x.shape),
        models=[],
    )
    for seed in (56, 156, 256):
        net, trace = fit(x, y, weights, seed)
        bundle.append(net)
        h = hashlib.sha256()
        for t in (net[0], net[1], *net[2].parameters()):
            h.update(t.detach().numpy().tobytes())
        log["models"].append(
            dict(
                seed=seed,
                loss=trace,
                digest=h.hexdigest(),
                parameters=sum(p.numel() for p in net[2].parameters()),
            )
        )
    return bundle, log


def build(c52, c53):
    return fit_docs(documents(c52, c53))


def dev(bundle, cache):
    from audit54 import spec
    from audit53 import rows, R

    data = spec()
    saved = rows(R.parent / "55/dev.jsonl")
    records = []
    for g, r in zip(data["packets"], saved, strict=True):
        b, ims = read_packet(data, g, cache)
        pred = probabilities(bundle, inputs(b, ims))
        if len(pred) != len(r["after"]):
            raise ValueError
        records.append(dict(packet=r["packet"], scores=pred, before=r["after"]))
    return records


if __name__ == "__main__":
    net, log = build(*map(Path, sys.argv[1:3]))
    print(log, flush=True)
    log["dev"] = dev(net, Path(sys.argv[3]))
    with Path(sys.argv[4]).open("x") as f:
        json.dump(log, f, indent=1)
