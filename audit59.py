"""Score a frozen, paired boundary benchmark using only the standard library."""

import hashlib, json
from pathlib import Path

R = Path(__file__).resolve().parent / "records/59"


def spec():
    b = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(b).hexdigest()
        != "ceeeef57d4fc5a88b4ba780b55b5443fa1cfa78bd714561aa785223c2c00a9ca"
    ):
        raise ValueError("reference changed")
    return json.loads(b)


def validate(s):
    seen = {}
    if list(s["docs"]) != [k for g in s["packets"] for k in g]:
        raise ValueError("document order")
    for k, d in s["docs"].items():
        if (
            d["pages"] != len(d["pixels"])
            or d["pages"] != d["last"] - d["first"] + 1
            or not d["max_prior"] < 0.94
        ):
            raise ValueError(k)
        for i, pixel in enumerate(d["pixels"], 1):
            if pixel in seen:
                old, j = seen[pixel]
                if k != old or not any(
                    i >= int(a) and i - int(a) == j - b and b <= j < int(a)
                    for a, b in d.get("copy", {}).items()
                ):
                    raise ValueError("duplicate outside paired copy")
            else:
                seen[pixel] = k, i
    return len(seen)


import math, sys
from collections import Counter, defaultdict
from audit53 import rows, evaluate
from audit58 import R as previous, spec as development, table, times
from stage58.policy import decide as prior
from stage59.policy import decide


def score(s, record, g):
    base = record["base"]
    before = base["after"]
    after = record["after"]
    if before != prior(base) or after != decide(base, record["obs"]):
        raise ValueError("policy drift")
    docs = [dict(s["docs"][k], key=k) for k in g]
    if base["pages"] != sum(d["pages"] for d in docs):
        raise ValueError("page count")
    totals = {}
    for method, decisions in [("before", before), ("after", after)]:
        c, d = evaluate(docs, decisions)
        c["edges"] = len(decisions)
        c["silent"] = sum(not decisions[k - 2]["review"] for k in d["missed"])
        c["all_review"] = int(c["review"] == c["edges"])
        c["review_no_split"] = sum(b["review"] and not b["split"] for b in decisions)
        c["multi_doc"] = sum(x["pages"] > 1 for x in docs)
        c["multi_hit"] = sum(
            x["pages"] > 1 and x["key"] not in d["failed"] for x in docs
        )
        p = 1
        for x in docs:
            for a in x.get("enclosures", []):
                c["attached_consent"] += 1
                c["cut_consent"] += decisions[p + a - 3]["split"]
            p += x["pages"]
        totals[method] = dict(counts=c, **d)
    return totals


def process(folder=R):
    validate(spec())
    packets = []
    groups = defaultdict(lambda: defaultdict(Counter))
    edges = []
    docs = []
    latency = []
    for mode, s in [("dev", development()), ("test", spec())]:
        variants = (
            ["original"] if mode == "dev" else ["original", "repeat", "reordered"]
        )
        data = rows(folder / (mode + ".jsonl"))
        timing = rows(folder / (mode + "-ms.jsonl"))
        frozen = rows(previous / "results.jsonl")
        n = len(s["packets"])
        if len(data) != n * len(variants) or len(timing) != len(data):
            raise ValueError("missing packets")
        for j, (r, t) in enumerate(zip(data, timing, strict=True)):
            i = j % n
            v = variants[j // n]
            if any(o["packet"] != i + 1 or o["variant"] != v for o in (r, t)):
                raise ValueError("order")
            if (
                mode == "dev"
                and dict(**r["base"], variant=v, packet=i + 1, prior=frozen[i]["prior"])
                != frozen[i]
            ):
                raise ValueError("stage 58 not reproduced")
            if (
                any(
                    not math.isfinite(t[k]) or t[k] <= 0
                    for k in ("shared_ms", "extra_ms", "total_ms")
                )
                or abs(t["shared_ms"] + t["extra_ms"] - t["total_ms"]) > 1e-6
            ):
                raise ValueError("invalid timing")
            meta = dict(
                dataset=mode,
                variant=v,
                packet=i + 1,
                issuer=s["issuers"][i],
                track=s["tracks"][i],
            )
            latency.append(
                dict(**meta, **{k: t[k] for k in ("shared_ms", "extra_ms", "total_ms")})
            )
            if v == "repeat":
                if r != dict(data[i], variant=v):
                    raise ValueError("repeat changed")
                continue
            g = s["packets"][i]
            if v == "reordered":
                g = g[1:] + g[:1]
            totals = score(s, r, g)
            packets.append(dict(**meta, **totals))
            label = mode + "_" + v
            for name in (
                label,
                label + "_" + s["tracks"][i],
                label + "_issuer_" + meta["issuer"],
            ):
                for method, stats in totals.items():
                    groups[name][method].update(stats["counts"])
            p = 1
            starts = set()
            for k in g:
                x = s["docs"][k]
                starts.add(p)
                docs.append(
                    dict(
                        **meta,
                        key=k,
                        title=x["title"],
                        start=p,
                        end=p + x["pages"] - 1,
                        **{
                            m: int(k not in stats["failed"])
                            for m, stats in totals.items()
                        }
                    )
                )
                p += x["pages"]
            b = r["base"]
            for pos, (a, o, y) in enumerate(
                zip(b["after"], r["obs"], r["after"], strict=True), 2
            ):
                idx = pos - 2
                edges.append(
                    dict(
                        **meta,
                        page=pos,
                        truth=int(pos in starts),
                        before=a["split"],
                        after=y["split"],
                        review58=int(a["review"]),
                        review59=int(y["review"]),
                        reason=y["reason"],
                        signals="|".join(k for k, vv in o.items() if vv),
                        score57=b["scores"][idx],
                        score58=b["expanded"][idx],
                        first_decision=b["before"][idx]["split"],
                        veto=b["fast"][idx]["reason"]
                    )
                )
    time_stats = {
        k: times(
            [
                x[k]
                for x in latency
                if x["dataset"] == "test" and x["variant"] != "reordered"
            ]
        )
        for k in ("shared_ms", "extra_ms", "total_ms")
    }
    a, b = [groups["test_original"][k] for k in ("before", "after")]
    verdict = (
        b["fn"] < a["fn"]
        and b["silent"] <= a["silent"]
        and b["exact_docs"] > a["exact_docs"]
        and b["fp"] <= a["fp"]
    )
    summary = dict(
        passes=verdict,
        groups=groups,
        timing=time_stats,
        packets=packets,
        repeat_equal=True,
    )
    return {
        "summary.json": json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        "boundaries.csv": table(edges),
        "documents.csv": table(docs),
        "timing.csv": table(latency),
        "missed.csv": table([x for x in edges if x["truth"] and not x["before"]]),
    }


if __name__ == "__main__":
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else R
    files = process(folder)
    if "--write" in sys.argv[2:]:
        for name, b in files.items():
            with (folder / name).open("x", encoding="utf8", newline="") as f:
                f.write(b)
    else:
        sys.stdout.buffer.write(files["summary.json"].encode())
