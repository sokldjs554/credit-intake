"""Rescore frozen outputs without models or network access."""

import hashlib, json
from pathlib import Path

R = Path(__file__).resolve().parent / "records/58"


def spec():
    b = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(b).hexdigest()
        != "07bc9b12f82544e45cf159e4b2aedbb30df8cb492eb86222a5835db7fb4ca857"
    ):
        raise ValueError("reference changed")
    return json.loads(b)


import csv, io, math, statistics, sys
from collections import Counter, defaultdict
from audit53 import rows, evaluate
from stage57.veto import revise
from stage58.policy import decide


def count(s, r, g, key):
    docs = [dict(s["docs"][k], key=k) for k in g]
    c, d = evaluate(docs, r[key])
    c["unmarked"] = c["fp"] + c["fn"] - c["found"]
    c["missed_unmarked"] = sum(not r[key][i - 2]["review"] for i in d["missed"])
    for doc in docs:
        t = doc["category"]
        c[t + "_n"] += 1
        c[t + "_exact"] += int(doc["key"] not in d["failed"])
    return c, d


def groups(i):
    yield "all"
    if i in (1, 2):
        yield "finance"
    if i in (1, 2, 3, 4, 6, 7, 8):
        yield "unseen"
    if i in (3, 4):
        yield "public_finance"
    if i in (6, 7, 8):
        yield "adjacent"
    if i == 5:
        yield "mixed"
    if i >= 9:
        yield "known"


def table(records):
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=list(records[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(records)
    return out.getvalue()


def times(xs):
    if not all(math.isfinite(x) and x > 0 for x in xs):
        raise ValueError("timing")
    return dict(
        n=len(xs),
        median=round(statistics.median(xs), 3),
        p95=round(sorted(xs)[math.ceil(0.95 * len(xs)) - 1], 3),
        sum=round(sum(xs), 3),
    )


def process(folder=R):
    s = spec()
    results = rows(folder / "results.jsonl")
    durations = rows(folder / "timing.jsonl")
    n = len(s["packets"])
    if len(results) != 3 * n or len(durations) != 3 * n:
        raise ValueError("incomplete runs")
    groupscores = defaultdict(lambda: defaultdict(Counter))
    packets = []
    edges = []
    latency = []
    docs = []
    for j, (r, t) in enumerate(zip(results, durations, strict=True)):
        mode = ["original", "repeat", "reordered"][j // n]
        i = j % n + 1
        if any(x["variant"] != mode or x["packet"] != i for x in (r, t)):
            raise ValueError("ordering")
        if r["fast"] != revise(r, r["tags"]) or r["after"] != decide(r):
            raise ValueError("decision mismatch")
        if mode == "repeat" and r != dict(results[i - 1], variant=mode):
            raise ValueError("repeat mismatch")
        g = s["packets"][i - 1]
        if mode == "reordered":
            g = g[1:] + g[:1]
        expected = sum(s["docs"][k]["pages"] for k in g)
        if r["pages"] != expected or any(
            not 0 <= r[k] <= expected for k in ["top", "bottom"]
        ):
            raise ValueError("page counts")
        order = ["prior", "after"][:: 1 if (i + j // n) % 2 else -1]
        if t["order"] != order:
            raise ValueError("timing order")
        times([t["prior"], t["after"]])
        meta = dict(variant=mode, packet=i, issuer=s["issuers"][i - 1])
        latency.append(
            dict(
                **meta,
                pages=expected,
                first=order[0],
                prior_ms=t["prior"],
                after_ms=t["after"],
                header_ocr=r["top"],
                footer_ocr=r["bottom"]
            )
        )
        if mode == "repeat":
            continue
        packet_score = dict(**meta)
        r = r.copy()
        r["no_expansion"] = decide(dict(r, expanded=r["scores"]))
        for method in ("prior", "fast", "no_expansion", "after"):
            c, d = count(s, r, g, method)
            packet_score[method] = dict(counts=c, **d)
            for label in groups(i):
                groupscores[mode + "_" + label][method].update(c)
        packets.append(packet_score)
        p = 1
        starts = set()
        for k in g:
            doc = s["docs"][k]
            starts.add(p)
            docs.append(
                dict(
                    **meta,
                    key=k,
                    title=doc["title"],
                    category=doc["category"],
                    start=p,
                    end=p + doc["pages"] - 1,
                    **{
                        m: int(k not in packet_score[m]["failed"])
                        for m in ("prior", "fast", "no_expansion", "after")
                    }
                )
            )
            p += doc["pages"]
        for pos in range(2, p):
            a = pos - 2
            b = r["after"][a]
            edges.append(
                dict(
                    **meta,
                    page=pos,
                    truth=int(pos in starts),
                    prior=r["prior"][a]["split"],
                    fast=r["fast"][a]["split"],
                    no_expansion=r["no_expansion"][a]["split"],
                    after=b["split"],
                    review=int(b["review"]),
                    reason=b["reason"],
                    score57=r["scores"][a],
                    score58=r["expanded"][a]
                )
            )
    speed = {k: times([t[k] for t in durations[: 2 * n]]) for k in ["prior", "after"]}
    speed["wins"] = sum(t["prior"] > t["after"] for t in durations[: 2 * n])
    speed["passes"] = all(
        speed["prior"][k] > speed["after"][k] for k in ("median", "p95", "sum")
    )

    def gain(group, k="exact_docs"):
        a = groupscores["original_" + group]
        return a["after"][k] - a["prior"][k]

    result = dict(
        groups=groupscores,
        packets=packets,
        speed_ms=speed,
        repeat_equal=True,
        finance_gain=gain("finance"),
        multi_gain=gain("all", "multi_exact"),
        unseen_gain=gain("unseen"),
        ocr_top=sum(t["header_ocr"] for t in latency[:n]),
        ocr_bottom=sum(t["footer_ocr"] for t in latency[:n]),
    )
    result["additional"], extra = additional(folder)
    return {
        "additional.csv": extra,
        "summary.json": json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        "boundaries.csv": table(edges),
        "documents.csv": table(docs),
        "timing.csv": table(latency),
    }


def challenge():
    raw = (R / "challenge.json").read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "2dc12d9b63aec6c307ac88868bc8147c6bd57d8bbbb9983df00429b4cbba60a9"
    ):
        raise ValueError("challenge changed")
    x = json.loads(raw)
    s = spec()
    for key in ["sources", "docs"]:
        if set(s[key]) & set(x[key]):
            raise ValueError("duplicate challenge")
        s[key].update(x[key])
    s.update(packets=x["packets"], focus=x["focus"])
    return s


def additional(folder):
    s = challenge()
    group = Counter()
    cards = []
    for i, (focus, g, r) in enumerate(
        zip(s["focus"], s["packets"], rows(folder / "challenge.jsonl"), strict=True), 1
    ):
        if (
            r["packet"] != i
            or r["after"] != decide(r)
            or r["fast"] != revise(r, r["tags"])
        ):
            raise ValueError("challenge drift")
        if focus and (len(g) < 3 or g[1] != focus):
            raise ValueError("middle")
        fresh = i > 9
        start = 1
        counts = {m: count(s, r, g, m)[1] for m in ("prior", "after")}
        for k in g:
            d = s["docs"][k]
            end = start + d["pages"] - 1
            if fresh or focus == k:
                row = dict(
                    sample="new" if fresh else "middle",
                    packet=i,
                    issuer=d["issuer"],
                    key=k,
                    title=d["title"],
                    start=start,
                    end=end,
                )
                for m, detail in counts.items():
                    hit = int(k not in detail["failed"])
                    row[m] = hit
                    row[m + "_start"] = int(start not in detail["missed"])
                    row[m + "_end"] = int(end + 1 not in detail["missed"])
                    row[m + "_uncut"] = int(
                        not any(start < x <= end for x in detail["extra"])
                    )
                    group[row["sample"] + "_" + m] += hit
                group[row["sample"] + "_n"] += 1
                cards.append(row)
            start = end + 1
    return group, table(cards)


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else R
    files = process(root)
    if "--write" in sys.argv[2:]:
        for name, data in files.items():
            with (root / name).open("x", encoding="utf8", newline="") as f:
                f.write(data)
    else:
        sys.stdout.buffer.write(files["summary.json"].encode())
