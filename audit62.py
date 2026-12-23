"""Standard library replay and integrity checks."""

from pathlib import Path
import json, hashlib
from audit59 import validate
from audit61 import spec as dev

R = Path(__file__).resolve().parent / "records/62"


def spec():
    b = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(b).hexdigest()
        != "8819bc20365c2f2b58cad3579c772429fd561efb943f5e881d74d459f6422f85"
    ):
        raise ValueError("reference changed")
    d = json.loads(b)
    validate(d)
    return d


def jobs():
    for variant in ["dev", "original", "repeat", "reordered", "jpeg", "dev_jpeg"]:
        s = dev() if variant.startswith("dev") else spec()
        for i, g in enumerate(s["packets"], 1):
            yield variant, s, i, (g[1:] + g[:1] if variant == "reordered" else g)


import sys, math
from collections import Counter, defaultdict
from audit60 import measure, score, table, times, rows
from audit61 import R as old
from stage61.policy import decide as prior
from stage62.policy import decide


def verify(r, s, g):
    rec = r["rec"]
    score(s, rec, g)
    if (
        prior(rec, r["old"]) != r["before"]
        or decide(r["before"], r["features"]) != r["after"]
    ):
        raise ValueError("decision mismatch")
    if not 0 <= r["wide_pages"] - sum(x["reread"] for x in r["old"]["local"]) <= 1:
        raise ValueError("OCR count")
    if any(type(x) is not bool for row in r["features"] for x in row.values()):
        raise ValueError("noncategorical feature")
    return dict(before=r["before"], after=r["after"])


def process(folder=R):
    data = rows(folder / "predictions.jsonl")
    clocks = rows(folder / "timing.jsonl")
    references = {
        (r["variant"], r["packet"]): r for r in rows(old / "predictions.jsonl")
    }
    groups = defaultdict(lambda: defaultdict(Counter))
    timing = defaultdict(list)
    original = {}
    boundaries = []
    documents = []
    runtime = []
    sweeps = defaultdict(Counter)
    for (v, s, i, g), r, t in zip(jobs(), data, clocks, strict=True):
        if any((z["variant"], z["packet"]) != (v, i) for z in (r, t)):
            raise ValueError("key mismatch")
        methods = verify(r, s, g)
        if v.startswith("dev"):
            ref = references["jpeg" if "jpeg" in v else "original", i]
            if (
                r["rec"] != ref["rec"]
                or r["before"] != ref["after"]
                or r["old"] != ref["features"]
            ):
                raise ValueError("61 replay mismatch")
        if "repeat" in v:
            k = "jpeg" if "jpeg" in v else "original"
            if dict(r, variant=k) != original[k, i]:
                raise ValueError("unstable repeat")
        else:
            original[v, i] = r
        labels = [v]
        if not v.startswith("dev"):
            track = s["tracks"][i - 1]
            labels.append(v + "_" + track)
            if track != "bank":
                labels.append(v + "_insurance")
        else:
            labels.append(v + "_" + s["tracks"][i - 1])
        meta = dict(variant=v, packet=i)
        docs = [dict(s["docs"][k], key=k) for k in g]
        failures = {}
        for method, y in methods.items():
            c, d = measure(docs, y)
            failures[method] = d["failed"]
            for label in labels:
                groups[label][method].update(c)
        for level in [2, 3, 4, 5]:
            c, d = measure(
                docs, [dict(x, review=x["level"] >= level) for x in methods["after"]]
            )
            for label in labels:
                sweeps[label, level].update(c)
        starts = set()
        p = 1
        for doc in docs:
            starts.add(p)
            documents.append(
                dict(
                    **meta,
                    key=doc["key"],
                    issuer=doc["issuer"],
                    title=doc["title"],
                    first=p,
                    last=p + doc["pages"] - 1,
                    **{m: int(doc["key"] not in f) for m, f in failures.items()}
                )
            )
            p += doc["pages"]
        for j, (b, y, flags) in enumerate(
            zip(
                r["before"],
                r["after"],
                r["features"],
                strict=True,
            ),
            2,
        ):
            boundaries.append(
                dict(
                    **meta,
                    right=j,
                    truth=int(j in starts),
                    before=b["split"],
                    review_before=int(b["review"]),
                    old_reason=b["reason"],
                    removed=int(b["review"] and not y["review"]),
                    added=int(y["review"] and not b["review"]),
                    fixed=int(
                        b["split"] != (j in starts) and y["split"] == (j in starts)
                    ),
                    broken=int(
                        b["split"] == (j in starts) and y["split"] != (j in starts)
                    ),
                    after=y["split"],
                    review_after=int(y["review"]),
                    reason=y["reason"],
                    level=y["level"],
                    **{k: int(value) for k, value in flags.items()}
                )
            )
        if not all(
            math.isfinite(t[x]) and t[x] > 0
            for x in ("before_ms", "extra_ms", "after_ms")
        ):
            raise ValueError("timer")
        if abs(t["before_ms"] + t["extra_ms"] - t["after_ms"]) > 1e-6:
            raise ValueError("timer sum")
        line = dict(**t, wide_pages=r["wide_pages"])
        runtime.append(line)
        for label in labels:
            timing[label].append(line)
    lat = {
        tag: dict(
            **{
                m: times([t[m] for t in batch])
                for m in ("before_ms", "extra_ms", "after_ms")
            },
            wide_pages=sum(t["wide_pages"] for t in batch)
        )
        for tag, batch in timing.items()
    }
    risk = [
        dict(
            group=g,
            min_level=l,
            **{
                k: c[k]
                for k in ("edges", "review", "fn", "silent", "fp", "silent_fp", "found")
            }
        )
        for (g, l), c in sweeps.items()
    ]
    comparison = []
    for group, pair in groups.items():
        a, b = pair["before"], pair["after"]
        comparison.append(
            dict(
                group=group,
                docs=a["docs"],
                old_exact=a["exact_docs"],
                new_exact=b["exact_docs"],
                old_review=a["review"],
                new_review=b["review"],
                edges=a["edges"],
                old_unmarked=a["silent"] + a["silent_fp"],
                new_unmarked=b["silent"] + b["silent_fp"],
                passed=int(
                    b["review"] < a["review"]
                    and b["exact_docs"] >= a["exact_docs"]
                    and b["silent"] <= a["silent"]
                    and b["silent_fp"] <= a["silent_fp"]
                ),
            )
        )
    return {
        "comparison.csv": table(comparison),
        "summary.json": json.dumps(
            dict(groups=groups, latency=lat), indent=2, ensure_ascii=False
        )
        + "\n",
        "documents.csv": table(documents),
        "boundaries.csv": table(boundaries),
        "timing.csv": table(runtime),
        "risk.csv": table(risk),
    }


if __name__ == "__main__":
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else R
    output = process(folder)
    if "--write" in sys.argv:
        for k, v in output.items():
            (folder / k).write_bytes(v.encode())
    sys.stdout.buffer.write(output["summary.json"].encode())
