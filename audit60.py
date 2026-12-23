"""Recalculate stage 60 from paired records, offline."""

import hashlib, json
from pathlib import Path

R = Path(__file__).resolve().parent / "records/60"


def spec():
    b = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(b).hexdigest()
        != "ea64b69e8025a352514c1012e4207c26e13541ab95a14553fcf5d12fe84d6f71"
    ):
        raise ValueError("reference changed")
    return json.loads(b)


from collections import defaultdict, Counter
import sys
from audit53 import evaluate, rows
from audit58 import table, times
from audit59 import R as prior, spec as dev, development as reg, validate, score
from stage60.policy import decide


def measure(docs, y):
    c, d = evaluate(docs, y)
    c["edges"] = len(y)
    c["silent"] = sum(not y[k - 2]["review"] for k in d["missed"])
    c["silent_fp"] = sum(not y[k - 2]["review"] for k in d["extra"])
    c["multi_doc"] = sum(x["pages"] > 1 for x in docs)
    c["multi_hit"] = sum(x["pages"] > 1 and x["key"] not in d["failed"] for x in docs)
    p = 1
    for x in docs:
        for a in x.get("enclosures", []):
            c["attached_consent"] += 1
            c["cut_consent"] += y[p + a - 3]["split"]
        p += x["pages"]
    return c, d


def process(folder=R):
    s = spec()
    validate(s)
    pred = rows(folder / "predictions.jsonl")
    ms = rows(folder / "timing.jsonl")
    groups = defaultdict(lambda: defaultdict(Counter))
    durations = defaultdict(list)
    risk = defaultdict(Counter)
    edges, documents, original = [], [], {}
    old = {"dev": rows(prior / "test.jsonl"), "reg": rows(prior / "dev.jsonl")}
    jobs = [
        (v, t, i, g)
        for v, t in [("dev", dev()), ("reg", reg())]
        + [(k, s) for k in ("original", "repeat", "reordered", "jpeg")]
        for i, g in enumerate(t["packets"], 1)
    ]
    for (v, t, i, g), r, time in zip(jobs, pred, ms, strict=True):
        if any((z["variant"], z["packet"]) != (v, i) for z in [r, time]):
            raise ValueError("packet order")
        if abs(time["shared_ms"] + time["extra_ms"] - time["total_ms"]) > 1e-5:
            raise ValueError("timer")
        durations[v].append(time)
        if v == "reordered":
            g = g[1:] + g[:1]
        if v == "original":
            original[i] = r
        if v == "repeat" and dict(r, variant="original") != original[i]:
            raise ValueError("unstable repeat")
        rec = r["rec"]
        if v in old and any(rec[k] != old[v][i - 1][k] for k in rec):
            raise ValueError("old processor drift")
        score(t, rec, g)
        docs = [dict(t["docs"][k], key=k) for k in g]
        new = decide(rec, r["features"])
        if new != r["after"]:
            raise ValueError("decision drift")
        if not 0 <= r["ocr_pages"] - sum(x["scan"] for x in r["features"]) <= 1:
            raise ValueError("OCR count")
        if v == "jpeg" and r["ocr_pages"] != rec["base"]["pages"]:
            raise ValueError("text layer")
        modes = {
            "before": rec["after"],
            "no_read": decide(rec, r["no_read"]),
            "after": new,
        }
        tags = [v]
        if t is s:
            tags.append(v + "_" + ("financial" if i <= 3 else s["tracks"][i - 1]))
        meta = dict(variant=v, packet=i, issuer=docs[0].get("issuer", ""))
        failed = {}
        for m, y in modes.items():
            c, d = measure(docs, y)
            failed[m] = d["failed"]
            for tag in tags:
                groups[tag][m].update(c)
        for level in (2, 3, 4, 5):
            c, _ = measure(docs, [dict(x, review=x["level"] >= level) for x in new])
            for tag in tags:
                risk[tag, level].update(c)
        starts = set()
        p = 1
        for doc in docs:
            starts.add(p)
            documents.append(
                dict(
                    **meta,
                    key=doc["key"],
                    first=p,
                    last=p + doc["pages"] - 1,
                    title=doc.get("title", ""),
                    **{m: int(doc["key"] not in failed[m]) for m in modes}
                )
            )
            p += doc["pages"]
        for j, y in enumerate(new, 2):
            b = rec["after"][j - 2]
            edges.append(
                dict(
                    **meta,
                    right=j,
                    truth=int(j in starts),
                    before=b["split"],
                    review_before=int(b["review"]),
                    prior=b["reason"],
                    no_read=modes["no_read"][j - 2]["split"],
                    after=y["split"],
                    review_after=int(y["review"]),
                    reason=y["reason"],
                    level=y["level"],
                    **{k: int(z) for k, z in r["features"][j - 2].items()}
                )
            )
    summary = dict(
        groups=groups,
        latency_ms={
            k: {
                m: times([x[m] for x in z])
                for m in ("shared_ms", "extra_ms", "total_ms")
            }
            for k, z in durations.items()
        },
        ocr_pages={
            v: sum(r["ocr_pages"] for r in pred if r["variant"] == v) for v in durations
        },
    )
    return {
        "summary.json": json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        "boundaries.csv": table(edges),
        "documents.csv": table(documents),
        "timing.csv": table(ms),
        "risk.csv": table(
            [
                dict(
                    group=g,
                    min_level=l,
                    **{
                        k: c[k]
                        for k in (
                            "edges",
                            "review",
                            "fn",
                            "silent",
                            "fp",
                            "silent_fp",
                            "found",
                        )
                    }
                )
                for (g, l), c in risk.items()
            ]
        ),
    }


if __name__ == "__main__":
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else R
    output = process(folder)
    if "--write" in sys.argv:
        for k, v in output.items():
            (folder / k).write_bytes(v.encode())
    sys.stdout.buffer.write(output["summary.json"].encode())
