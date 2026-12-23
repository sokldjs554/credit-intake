"""Re-run only input extraction and the 63 decision on earlier 62B records."""
import sys
from pathlib import Path

from stage58.pipeline import render, fitz, read_missing
from stage57.layout import layout
from stage59.data import packet
from stage61.reading import selective
from stage62.policy import evidence
from stage62.refine import roles
from stage63.policy import features, decide
from audit62 import R as first, jobs, rows, table, measure
from audit62b import R as second


def read(pdf):
    images = render(pdf)
    with fitz.open(stream=pdf,filetype="pdf") as f:
        native = [p.get_text(sort=True) for p in f]
        headers = [layout(p, im, txt).page.header
                   for p, im, txt in zip(f, images, native, strict=True)]
    short = read_missing(pdf, headers)
    texts = [(n, short.get(j,"")) for j,n in enumerate(native)]
    return texts, selective(pdf, texts), roles(native)


def run(root):
    saved = {(r["variant"], r["packet"]):r for r in rows(second/"regression.jsonl")}
    output = []
    for (v,s,i,g), r in zip(jobs(), rows(first/"predictions.jsonl"), strict=True):
        if v not in ("dev","original"):
            continue
        old = saved[v,i]
        folder = "61" if v=="dev" else "62"
        texts, wide, native = read(packet(s,g,root/folder))
        if native != old["roles"] or evidence(texts,wide) != r["features"]:
            raise ValueError("historical extraction changed")
        y = decide(old["final"],r["before"],features(texts,wide))
        docs = [dict(s["docs"][k],key=k) for k in g]
        for label, pred in (("v62b",old["final"]),("v63",y)):
            c,_ = measure(docs,pred)
            output.append(dict(stage=folder,packet=i,method=label,**{key:c[key] for key in
                            ("docs","exact_docs","fn","fp","review","silent","silent_fp")}))
    return table(output)


if __name__ == "__main__":
    sys.stdout.buffer.write(run(Path(sys.argv[1])).encode())
