"""Separate lock for the second evaluation after observing A."""

import json, hashlib
from pathlib import Path
from audit62 import validate, spec as previous, dev

R = Path(__file__).resolve().parent / "records/62b"


def spec():
    b = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(b).hexdigest()
        != "b88a78a2c66c02ba60aae48be584276a24eab573431c6555ef87c560f368f1a1"
    ):
        raise ValueError("wrong B plan")
    s = json.loads(b)
    validate(s)
    return s


def jobs():
    for v in ("original", "repeat", "reordered", "jpeg"):
        s = spec()
        for i, g in enumerate(s["packets"], 1):
            yield v, s, i, (g[1:] + g[:1] if v == "reordered" else g)


import sys, math
from collections import defaultdict, Counter
import audit62 as first
from audit62 import rows, table, times, measure
from stage62.refine import refine


def aggregate(folder=R):
    records = rows(folder / "predictions.jsonl")
    clocks = rows(folder / "timing.jsonl")
    cases = rows(folder / "regression.jsonl")
    refs = {(r["variant"], r["packet"]): r for r in rows(first.R / "predictions.jsonl")}
    groups = defaultdict(lambda: defaultdict(Counter))
    durations = defaultdict(list)
    edges = []
    docs = []
    comparison = []
    hist = {}

    def score(v, s, i, g, r, extra, t):
        targets = [dict(s["docs"][k], key=k) for k in g]
        methods = first.verify(r, s, g)
        y = refine(r, extra["roles"])
        if y != extra["final"]:
            raise ValueError("role drift")
        methods = {"base": methods["before"], "a": methods["after"], "b": y}
        tags = [v, v + "_" + s["tracks"][i - 1]]
        fail = {}
        for name, predictions in methods.items():
            c, d = measure(targets, predictions)
            for tag in tags:
                groups[tag][name].update(c)
            fail[name] = d["failed"]
        if t:
            if (
                not all(
                    math.isfinite(x) and x > 0
                    for x in (
                        t["before_ms"],
                        t["extra_ms"],
                        t["after_ms"],
                        t["added_ms"],
                        t["final_ms"],
                    )
                )
                or abs(t["final_ms"] - t["after_ms"] - t["added_ms"]) > 1e-6
                or abs(t["after_ms"] - t["before_ms"] - t["extra_ms"]) > 1e-6
            ):
                raise ValueError("timer drift")
            for tag in tags:
                durations[tag].append(t)
        p = 1
        starts = set()
        for doc in targets:
            starts.add(p)
            docs.append(
                dict(
                    variant=v,
                    packet=i,
                    key=doc["key"],
                    issuer=doc["issuer"],
                    title=doc["title"],
                    first=p,
                    last=p + doc["pages"] - 1,
                    **{m: int(doc["key"] not in fail[m]) for m in methods}
                )
            )
            p += doc["pages"]
        for j, (base, a, b, role) in enumerate(
            zip(*methods.values(), extra["roles"], strict=True), 2
        ):
            edges.append(
                dict(
                    variant=v,
                    packet=i,
                    right=j,
                    truth=int(j in starts),
                    base=base["split"],
                    a=a["split"],
                    b=b["split"],
                    base_review=int(base["review"]),
                    a_review=int(a["review"]),
                    b_review=int(b["review"]),
                    a_reason=a["reason"],
                    b_reason=b["reason"],
                    **{k: int(vv) for k, vv in role.items()}
                )
            )

    for (v, s, i, g), r, t in zip(jobs(), records, clocks, strict=True):
        if any((q["variant"], q["packet"]) != (v, i) for q in [r, t]):
            raise ValueError("key drift")
        if v == "original":
            hist[i] = r
        if v == "repeat" and dict(r, variant="original") != hist[i]:
            raise ValueError("repeat drift")
        score(v, s, i, g, r, r, t)
    reg = (z for z in first.jobs() if z[0] in ("dev", "original", "reordered"))
    for (v, s, i, g), e in zip(reg, cases, strict=True):
        if (e["variant"], e["packet"]) != (v, i):
            raise ValueError("wrong regression")
        score("reg_" + v, s, i, g, refs[v, i], e, None)
    for k, z in groups.items():
        base = z["base"]
        b = z["b"]
        passed = (
            b["exact_docs"] >= base["exact_docs"]
            and b["silent"] <= base["silent"]
            and b["silent_fp"] <= base["silent_fp"]
            and b["review"] < base["review"]
        )
        comparison.append(
            dict(
                group=k,
                docs=b["docs"],
                edges=b["edges"],
                **{
                    m + "_" + n: c[n]
                    for m, c in z.items()
                    for n in (
                        "exact_docs",
                        "fn",
                        "fp",
                        "review",
                        "silent",
                        "silent_fp",
                        "cut_consent",
                    )
                },
                passed=int(passed)
            )
        )
    latency = {
        k: {
            m: times([x[m] for x in z])
            for m in ("before_ms", "after_ms", "final_ms", "added_ms")
        }
        for k, z in durations.items()
    }
    return {
        "summary.json": json.dumps(
            dict(groups=groups, latency=latency), ensure_ascii=False, indent=2
        )
        + "\n",
        "documents.csv": table(docs),
        "boundaries.csv": table(edges),
        "comparison.csv": table(comparison),
        "timing.csv": table(clocks),
    }


if __name__ == "__main__":
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else R
    output = aggregate(folder)
    if "--write" in sys.argv:
        for k, v in output.items():
            (folder / k).write_bytes(v.encode())
    sys.stdout.buffer.write(output["summary.json"].encode())
