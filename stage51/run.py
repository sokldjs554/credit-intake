"""Score *only* the image stream. One normalized image PDF per packet."""

import sys
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter

import numpy as np
import torch
from stage46.corpus import references
from stage46.propose import Index, choose, title_features
from stage46.evaluate import degrade
from tools.demo_split import make_pdf
from tools.prepare_footer import ocr
from models.footer import parse_footer
from serving.split_pdf import render_pages
from .data import development, previous, held, sha
from .pair import PairHead, features


def prepare(cache22, cache25, model, cache):
    torch.set_num_threads(2)
    cache.mkdir(parents=True, exist_ok=True)
    model.mkdir(parents=True, exist_ok=True)
    refs = references(cache22, cache25)
    dev = list(development(cache))
    index = Index(model, refs)
    docs = [ims for _, _, ims in refs.values()] + dev
    sizes = [len(d) for d in docs]
    full = features(index, sum(docs, []), np.vstack([index.keys, index.embed(sum(dev, []))]))
    n = len(index.keys)
    heads = {
        "pair71": PairHead(tuple(x[:n] for x in full), sizes[: len(refs)], 15),
        "pair107": PairHead(full, sizes, 15),
    }
    print(
        "training",
        len(docs),
        sum(sizes),
        "positive",
        len(docs) * (len(docs) - 1),
        "negative",
        sum(sizes) - len(docs),
        flush=True,
    )
    return index, heads, previous(refs, dev)


def predict(index, heads, images):
    descriptors = features(index, images)
    scores = {k: h.predict(descriptors) for k, h in heads.items()}
    return {k: [int(x >= 0.5) for x in v] for k, v in scores.items()}, scores


def previous_page(im):
    return title_features(im), parse_footer(ocr(im, single_thread=True))


def compare(pages, index, heads, cache):
    # Cache identical single-page OCR calls across permutations, not boundary decisions.
    pdf = make_pdf(pages)
    _, images = render_pages(pdf)
    keys = [sha(im.tobytes()) for im in images]
    pending = {k: im for k, im in zip(keys, images) if k not in cache}
    with ThreadPoolExecutor(3) as pool:
        cache.update(zip(pending, pool.map(previous_page, pending.values())))
    tokens, counters = zip(*(cache[h] for h in keys))
    visual = index.score(images)[1:]
    old = [
        choose(s, t, l, r)
        for s, t, l, r in zip(visual, tokens[1:], counters[:-1], counters[1:], strict=True)
    ]
    pred, probs = predict(index, heads, images)
    pred["combined"] = [x[0] for x in old]
    pred["visual"] = [int(s >= 0.5) for s in visual]
    return dict(
        votes=pred,
        scores={k: [round(x, 7) for x in v] for k, v in probs.items()},
        old_reasons=[x[1] for x in old],
        review=[
            i
            for i, (p, a, b) in enumerate(
                zip(probs["pair107"], pred["combined"], pred["pair107"]), 2
            )
            if 0.35 <= p <= 0.65 or a != b
        ],
        registration=False,
    )


def run(c22, c25, model, cache, output):
    index, heads, history = prepare(c22, c25, model, cache)
    token_cache = {}
    packets = list(held(cache, history))
    with output.open("x") as f:
        for variant in ("original", "jpeg35", "order"):
            for i, docs in packets:
                if variant == "order":
                    docs = docs[1:] + docs[:1]
                pages = sum(docs, [])
                if variant == "jpeg35":
                    pages = [degrade(im) for im in pages]
                row = compare(pages, index, heads, token_cache)
                print(json.dumps(dict(packet=i, variant=variant, **row)), file=f, flush=True)
                print(variant, i, flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
