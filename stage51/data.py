"""Only the loader sees source identity and file boundaries."""

from pathlib import Path
import json
from stage46.corpus import manifest, fetch, render, sha, signature
from urllib.parse import quote
import numpy as np

HERE = Path(__file__).resolve().parents[1] / "records/51"


def development(cache):
    groups = manifest("46/manifest.json")["groups"]
    for g in groups:
        if g[0]["domain"] != "kr":
            continue
        for doc in g:
            h = doc["digest"]
            pages = render(fetch(cache / h, doc["url"], 1250000, h))
            if [sha(p.tobytes()) for p in pages] != doc["pixels"]:
                raise ValueError("development pixel mismatch")
            yield pages


def previous(refs, dev):
    vectors = []
    for group in [imgs for _, _, imgs in refs.values()] + dev:
        vectors.extend(signature(x) for x in group)
    return np.array(vectors)


def verify_disjoint(images, history):
    scores = np.stack([signature(im) for im in images]) @ history.T
    if float(scores.max()) >= 0.94:
        raise ValueError("historical duplicate")
    return round(float(scores.max()), 6)


def plan():
    raw = (HERE / "plan.json").read_bytes()
    if sha(raw) != "9823bfc53215c952c70729630e4e697f0edae2c261230d08ef0f22a795e9b3e5":
        raise ValueError("plan modified")
    return json.loads(raw)


def held(cache, history):
    spec = plan()
    seen = set()
    for i, group in enumerate(spec["packets"], 1):
        pages = []
        for k in group:
            d = spec["docs"][k]
            url = quote(d["url"], safe=":/%?&=()_-.")
            data = fetch(cache / k, url, 2200000, d["sha256"])
            ims = render(data)
            hashes = [sha(im.tobytes()) for im in ims]
            if hashes != d["pixels"] or len(set(hashes)) != d["pages"] or seen.intersection(hashes):
                raise ValueError("pixel mismatch or duplicate")
            verify_disjoint(ims, history)
            history = np.vstack([history] + [signature(im) for im in ims])
            seen.update(hashes)
            pages.append(ims)
        yield i, pages
