"""Public form ranges. No reference metadata crosses the predictor interface."""

from urllib.parse import quote
import fitz
import numpy as np
from stage52.data import fetch, sha, render, signature
from audit58 import spec


def assemble(s, g, cache):
    cache.mkdir(exist_ok=True, parents=True)
    with fitz.open() as joined:
        for key in g:
            d = s["docs"][key]
            ref = s["sources"][d["source"]]
            b = fetch(
                cache / d["source"],
                quote(ref["url"], safe=":/%?&=()_-.;+,"),
                25000000,
                ref["sha256"],
            )
            with fitz.open(stream=b, filetype="pdf") as src:
                joined.insert_pdf(src, from_page=d["first"] - 1, to_page=d["last"] - 1)
        pdf = joined.tobytes()
    return pdf


def packet(s, g, cache):
    pdf = assemble(s, g, cache)
    pixels = [sha(im.tobytes()) for im in render(pdf)]
    if pixels != [h for key in g for h in s["docs"][key]["pixels"]] or len(
        set(pixels)
    ) != len(pixels):
        raise ValueError("source pixels changed")
    return pdf


def verify(history, cache):
    if len(history) != 1268:
        raise ValueError("history incomplete")
    s = spec()
    for g in s["packets"]:
        images = render(packet(s, g, cache))
        for k in g:
            doc = s["docs"][k]
            x = np.stack([signature(im) for im in images[: doc["pages"]]])
            images = images[doc["pages"] :]
            v = float((x @ history.T).max())
            if not v < 0.94 or abs(v - doc["max_prior"]) > 1e-5:
                raise ValueError("similarity")
            history = np.vstack([history, x])
    from audit58 import challenge

    additional = challenge()
    for k, doc in additional["docs"].items():
        if k in s["docs"]:
            continue
        x = np.stack([signature(im) for im in render(packet(additional, [k], cache))])
        v = float((x @ history.T).max())
        if not v < 0.94 or abs(v - doc["max_prior"]) > 1e-5:
            raise ValueError("supplement similarity")
        history = np.vstack([history, x])
    print("checked", len(history))
    return history


if __name__ == "__main__":
    from pathlib import Path
    import sys
    from stage57.screen import run

    *previous, current = map(Path, sys.argv[1:])
    verify(run(*previous), current)
