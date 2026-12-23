"""Paired comparison. No external packages required."""

import json, hashlib
from pathlib import Path
from audit60 import spec as dev
from audit59 import validate

R = Path(__file__).resolve().parent / "records/61"


def spec():
    b = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(b).hexdigest()
        != "bbbb0b3fec21a1f15f520fd6e7ba280254303da981c4dffb6379922a95c9229a"
    ):
        raise ValueError("reference changed")
    s = json.loads(b)
    validate(s)
    return s


def jobs():
    for variant in (
        "dev",
        "original",
        "repeat",
        "reordered",
        "jpeg",
        "dev_jpeg",
        "jpeg_repeat",
    ):
        s = dev() if variant.startswith("dev") else spec()
        for i, g in enumerate(s["packets"], 1):
            if variant in ("jpeg_repeat", "dev_jpeg") and i > 3:
                continue
            yield variant, s, i, (g[1:] + g[:1] if variant == "reordered" else g)


import sys, math
from collections import Counter, defaultdict
from audit60 import measure, score, table, times, rows, R as old
from stage60.policy import decide as prior
from stage61.policy import decide


def verify(r, s, g):
    rec = r["rec"]
    score(s, rec, g)
    if prior(rec, r["old"]) != r["before"] or decide(rec, r["features"]) != r["after"]:
        raise ValueError("decision mismatch")
    if r["full"]["legacy"] != r["old"]:
        raise ValueError("wide view mismatch")
    if not 0 <= r["new_pages"] <= r["old_pages"] <= rec["base"]["pages"]:
        raise ValueError("invalid count")
    if "jpeg" in r["variant"] and r["old_pages"] != rec["base"]["pages"]:
        raise ValueError("text layer")
    for key, n in [("features", "new_pages"), ("full", "old_pages")]:
        if not 0 <= r[n] - sum(x["reread"] for x in r[key]["local"]) <= 1:
            raise ValueError("view count")
    return dict(before=r["before"], full=decide(rec, r["full"]), after=r["after"])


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
                raise ValueError("60 replay mismatch")
        if "repeat" in v:
            k = "jpeg" if "jpeg" in v else "original"
            if dict(r, variant=k) != original[k, i]:
                raise ValueError("unstable repeat")
        else:
            original[v, i] = r
        labels = [v]
        if not v.startswith("dev"):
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
        for j, (b, f, y, flags) in enumerate(
            zip(
                r["before"],
                methods["full"],
                r["after"],
                r["features"]["local"],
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
                    full=f["split"],
                    after=y["split"],
                    review_after=int(y["review"]),
                    reason=y["reason"],
                    level=y["level"],
                    **{k: int(value) for k, value in flags.items()}
                )
            )
        if not all(
            math.isfinite(t[x]) and t[x] > 0 for x in ("shared_ms", "old_ms", "new_ms")
        ):
            raise ValueError("timer")
        line = dict(
            **t,
            before_ms=t["shared_ms"] + t["old_ms"],
            after_ms=t["shared_ms"] + t["new_ms"],
            before_pages=r["old_pages"],
            after_pages=r["new_pages"]
        )
        runtime.append(line)
        for label in labels:
            timing[label].append(line)
    lat = {
        tag: dict(
            **{
                m: times([t[m] for t in batch])
                for m in ("before_ms", "after_ms", "shared_ms", "old_ms", "new_ms")
            },
            **{m: sum(t[m] for t in batch) for m in ("before_pages", "after_pages")}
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
    return {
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
