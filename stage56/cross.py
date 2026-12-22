"""Retrospective host-group cross-validation. No rules or pre-trained visual features."""

import json, sys
from pathlib import Path
from urllib.parse import urlparse
from .train import documents, fit_docs, first, PLAN, corpus, hold, read_packet, inputs, describe
from .model import probabilities
from audit54 import spec as prior54
from audit55 import spec as prior55


def fold(host):
    if any(v in host for v in ("kbstar", "kbcard", "kbinsure", "kbsec")):
        return "KB"
    if "shinhan" in host:
        return "Shinhan"
    if any(v in host for v in ("hsbc", "citibank", "standardchartered")):
        return "Citi-HSBC-SC"
    return "other"


def run(c52, c53, c54, c55, out):
    data = documents(c52, c53)
    labels = []
    for s in [first(), json.loads(PLAN.with_name("second.json").read_bytes()), corpus(), hold()]:
        for g in s["packets"]:
            labels.extend(s["docs"][k] for k in g)
    for cache, s, start in [(c54, prior54(), 0), (c55, prior55(), 1)]:
        for g in s["packets"][start:]:
            b, ims = read_packet(s, g, cache)
            pair = [inputs(b, ims), [describe(im, "") for im in ims]]
            i = 0
            for k in g:
                d = s["docs"][k]
                labels.append(d)
                n = d["pages"]
                data.append((urlparse(d["url"]).hostname, [v[i : i + n] for v in pair]))
                i += n
    if len({v["sha256"] for v in labels}) != len(data):
        raise ValueError("duplicate")
    for (host, v), d in zip(data, labels, strict=True):
        if host != urlparse(d["url"]).hostname or len(v[0]) != d["pages"]:
            raise ValueError("alignment")
    with out.open("x") as f:
        for name in sorted(set(fold(host) for host, _ in data)):
            train = [row for row in data if fold(row[0]) != name]
            test = sorted(
                [i for i, row in enumerate(data) if fold(row[0]) == name], key=lambda i: data[i][0]
            )
            if set(data[i][0] for i in test) & set(h for h, _ in train):
                raise ValueError
            bundle, log = fit_docs(train)
            pages = [p for i in test for p in data[i][1][0]]
            print(
                json.dumps(
                    dict(
                        group=name,
                        training=log,
                        documents=[
                            dict(
                                sha256=labels[i]["sha256"],
                                kind=labels[i]["kind"],
                                pages=labels[i]["pages"],
                                host=data[i][0],
                            )
                            for i in test
                        ],
                        scores=probabilities(bundle, pages),
                    )
                ),
                file=f,
                flush=True,
            )
            print(name, len(test), flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
