"""Original-PDF repeat and independent scoring of the review CLI output."""

from pathlib import Path
import json
import sys
import fitz
from .run import prepare
from .review import review
from .data import plan, fetch, quote


def merge(group, docs, cache):
    with fitz.open() as packet:
        for key in group:
            info = docs[key]
            b = fetch(cache / key, quote(info["url"], safe=":/%?&=()_-."), 2200000, info["sha256"])
            with fitz.open(stream=b, filetype="pdf") as part:
                packet.insert_pdf(part)
        return packet.tobytes()


def repeat(c22, c25, weights, cache, out):
    spec = plan()
    index, heads, _ = prepare(c22, c25, weights, cache)
    with out.open("x") as stream:
        for i, group in enumerate(spec["packets"], 1):
            pdf = merge(group, spec["docs"], cache)
            row = review(index, heads, pdf)
            print(json.dumps(dict(packet=i, **row)), file=stream, flush=True)
            print("replayed", i, flush=True)


if __name__ == "__main__":
    repeat(*map(Path, sys.argv[1:]))
