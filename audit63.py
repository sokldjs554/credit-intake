"""Offline paired audit, no OCR engine or third-party packages."""
import sys
import json
import hashlib
import math
from collections import Counter, defaultdict
from pathlib import Path

from audit59 import validate
from audit60 import rows, measure, table, times
from audit62 import verify
from audit62b import spec as old_spec, R as prior_dir
from stage62.refine import refine
from stage63.policy import decide
from stage63.infer import queue

R = Path(__file__).resolve().parent / "records/63"


def spec():
    b = (R / "plan.json").read_bytes()
    if hashlib.sha256(b).hexdigest() != "7a141f12c78bae835dda3bfc109779057de48dcf6c8ad517965e4b61ea6bcc08":
        raise ValueError("plan changed")
    s = json.loads(b)
    validate(s)
    return s


def jobs():
    for v in ["dev", "dev_jpeg", "test", "test_repeat", "test_reordered", "test_jpeg"]:
        s = old_spec() if v.startswith("dev") else spec()
        for i, g in enumerate(s["packets"], 1):
            yield v, s, i, g[1:]+g[:1] if v == "test_reordered" else g


def review_list(records, variant):
    pending = []
    seen = set()
    for r in records:
        if r["variant"] != variant:
            continue
        i = r["packet"]
        if i in seen:
            raise ValueError("duplicate packet")
        seen.add(i)
        pending.extend(dict(packet=i, **x) for x in queue(r) if x["review"])
    if not seen:
        raise ValueError("unknown variant")
    return sorted(pending, key=lambda x: (-x["changed"], x["packet"], x["right"]))


def check_row(r, s, g):
    verify(r, s, g)
    if refine(r, r["roles"]) != r["final"]:
        raise ValueError("62B mismatch")
    if any(type(value) is not bool for item in r["signals"] for value in item.values()):
        raise ValueError("invalid signal")
    if decide(r["final"], r["before"], r["signals"]) != r["proposed"]:
        raise ValueError("63 mismatch")
    if any(q["review"] != p["review"] for q, p in zip(queue(r), r["proposed"], strict=True)):
        raise ValueError("unreviewed change")


def check_clock(t, first):
    if t["legacy_first"] is not first:
        raise ValueError("pair order")
    for k, v in t.items():
        if k.endswith("_ms") and (not math.isfinite(v) or v <= 0):
            raise ValueError("invalid duration")
    for a, b, c in [("shared_ms", "post_ms", "total_ms"),
                    ("after_ms", "added_ms", "final_ms"),
                    ("before_ms", "extra_ms", "after_ms")]:
        if not math.isclose(t[a]+t[b], t[c]):
            raise ValueError("inconsistent duration")


def gate(c):
    current = c["v63"]
    return (not current["silent"] and not current["silent_fp"] and
            all(current["exact_docs"] >= c[k]["exact_docs"] and
                current["fn"] <= c[k]["fn"] and current["fp"] <= c[k]["fp"]
                for k in ("v61", "v62b")))


def audit(folder=R):
    src = rows(folder/"predictions.jsonl")
    timing = rows(folder/"timing.jsonl")
    refs = {(x["variant"],x["packet"]):x for x in rows(prior_dir/"predictions.jsonl")}
    groups = defaultdict(lambda: defaultdict(Counter))
    measured = defaultdict(list)
    docs_out, edges_out, originals = [], [], {}
    for (v, s, i, g), r, t in zip(jobs(), src, timing, strict=True):
        if any((x["variant"], x["packet"]) != (v, i) for x in (r, t)):
            raise ValueError("wrong or missing key")
        check_row(r, s, g)
        check_clock(t, (i + int("repeat" in v)) % 2 == 1)
        if v.startswith("dev"):
            source = "jpeg" if v.endswith("jpeg") else "original"
            old = refs[source, i]
            if {k:r[k] for k in old if k!="variant"} != {k:x for k,x in old.items() if k!="variant"}:
                raise ValueError("historical replay mismatch")
            group = v
        else:
            if v == "test":
                originals[i] = r
            if v == "test_repeat" and dict(r, variant="test") != originals[i]:
                raise ValueError("unstable prediction")
            group = s["tracks"][i-1] + v[4:]
        labels = [group]
        if group.startswith("new") and len(s["issuers"][i-1]) == 1:
            labels.append(group+"_same")
        if group in ("new", "new_repeat"):
            labels.append("new_paired")  # timings only
        for key in labels:
            measured[key].append(t)
        meta = dict(variant=v, group=group, packet=i)
        docs = [dict(s["docs"][k],key=k) for k in g]
        methods = dict(v61=r["before"], v62b=r["final"], v63=r["proposed"],
                       every=[dict(split=1,review=False) for _ in r["final"]])
        failures = {}
        for name, y in methods.items():
            stats, detail = measure(docs, y)
            failures[name] = detail["failed"]
            for label in labels:
                if label != "new_paired":
                    groups[label][name].update(stats)
        starts = set()
        start = 1
        for d in docs:
            starts.add(start)
            docs_out.append(dict(**meta, key=d["key"], issuer=d["issuer"], title=d["title"],
                                 first=start, last=start+d["pages"]-1,
                                 **{k:int(d["key"] not in failed) for k,failed in failures.items()}))
            start += d["pages"]
        for q in queue(r):
            j = q["right"]-2
            edges_out.append(dict(**meta, truth=int(q["right"] in starts), **q,
                                  base_review=int(r["before"][j]["review"]),
                                  prior_review=int(r["final"][j]["review"]),
                                  signals="|".join(k for k,b in r["signals"][j].items() if b)))
    passed = {name:gate(groups[name]) for name in ("new","new_jpeg","new_reordered")}
    durations = {k:{m:times([t[m] for t in data]) for m in
                    ("final_ms","total_ms","added_ms","post_ms")} for k,data in measured.items()}
    comparison = [dict(group=k, method=m, **{n:c[n] for n in
                  ("docs","exact_docs","multi_doc","multi_hit","edges","fn","fp","review",
                   "silent","silent_fp","packets","exact_packet")})
                  for k,methods in groups.items() for m,c in methods.items()]
    return {"comparison.csv":table(comparison), "documents.csv":table(docs_out),
            "boundaries.csv":table(edges_out), "timing.csv":table(timing),
            "review.csv":table(review_list(src,"test")),
            "summary.json":json.dumps(dict(groups=groups, timings=durations, gates=passed,
                                             automatic_registration=False), indent=2)+"\n"}


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv)>1 else R
    files = audit(out)
    if "--write" in sys.argv:
        for k,data in files.items():
            (out/k).write_bytes(data.encode())
    sys.stdout.buffer.write(files["summary.json"].encode())
