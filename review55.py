"""Counterfactual diagnostic only. No actual reviews, predictions or writes."""

from audit53 import evaluate
from audit55 import R, spec, rows, json
from collections import Counter


def ceiling():
    s = spec()
    out = {}
    for variant in ("original", "reordered", "jpeg"):
        result = {}
        for method in ("before", "middle", "after"):
            c = Counter()
            for r in rows(R / "test.jsonl"):
                if r["variant"] != variant or r["packet"] == 1:
                    continue
                g = s["packets"][r["packet"] - 1]
                if variant == "reordered":
                    g = g[1:] + g[:1]
                docs = [s["docs"][k] for k in g]
                p = 1
                truth = set()
                for doc in docs:
                    truth.add(p)
                    p += doc["pages"]
                ideal = [
                    dict(v, split=int(i in truth)) if v["review"] else v
                    for i, v in enumerate(r[method], 2)
                ]
                c.update(evaluate(docs, ideal)[0])
            result[method] = {
                k: c[k]
                for k in ("review", "exact_docs", "docs", "multi_exact", "multi", "fp", "fn")
            }
        out[variant] = result
    return dict(
        assumption="Every flagged boundary corrected perfectly, labels used only for this diagnostic",
        results=out,
    )


if __name__ == "__main__":
    print(json.dumps(ceiling(), indent=1))
