from pathlib import Path
import json
from urllib.parse import quote
import fitz
import numpy as np
from stage46.corpus import fetch, sha, render, signature
from stage51.data import verify_disjoint

PLAN = Path(__file__).resolve().parents[1] / "records/52/plan.json"


def plan():
    raw = PLAN.read_bytes()
    if sha(raw) != "fe076b669c75e092db42288fda43b874c5eb93ddd3345ac7e6bd32940470854e":
        raise ValueError("plan modified")
    return json.loads(raw)


def merge(group, docs, cache):
    with fitz.open() as packet:
        for k in group:
            d = docs[k]
            data = fetch(cache / k, quote(d["url"], safe=":/%?&=()_-."), 12000000, d["sha256"])
            with fitz.open(stream=data, filetype="pdf") as src:
                packet.insert_pdf(src)
        return packet.tobytes()


def verify(pdf, group, docs, hist):
    pages = render(pdf)
    pixels = [sha(p.tobytes()) for p in pages]
    expected = [h for k in group for h in docs[k]["pixels"]]
    if pixels != expected or len(set(pixels)) != len(pixels):
        raise ValueError("render changed or duplicate page")
    return verify_disjoint(pages, hist), np.stack([signature(p) for p in pages])
