"""Pure Python rescore of frozen page-level comparisons."""

from collections import Counter
from pathlib import Path
import hashlib, json, sys

HERE = Path(__file__).resolve().parent / "records"
R = HERE / "53"


def spec():
    raw = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "38df0565f117e40ca13f5a364087fc94f756c4628ee4af0ac982a57fba25c03d"
    ):
        raise ValueError("changed reference")
    return json.loads(raw)


def evaluate(docs, decisions):
    n = sum(d["pages"] for d in docs)
    if len(decisions) != n - 1 or any(
        type(r["split"]) is not int or r["split"] not in (0, 1) or type(r["review"]) is not bool
        for r in decisions
    ):
        raise ValueError("invalid boundary record")
    pred = {i for i, r in enumerate(decisions, 2) if r["split"]}
    flags = {i for i, r in enumerate(decisions, 2) if r["review"]}
    starts = [1] + sorted(pred) + [n + 1]
    bounds = [[a, b - 1] for a, b in zip(starts, starts[1:])]
    c = Counter(pages=n, packets=1, docs=len(docs))
    p = 1
    truth = set()
    failures = []
    for doc in docs:
        length = doc["pages"]
        if type(length) is not int or length < 1:
            raise ValueError("length")
        if p != 1:
            truth.add(p)
        hit = [p, p + length - 1] in bounds
        c["exact_docs"] += int(hit)
        if not hit:
            failures.append(doc.get("key", "-"))
        if length > 1 and doc["kind"] == "application":
            c["multi"] += 1
            c["multi_exact"] += int(hit)
            c["multi_uncut"] += int(not any(p < i < p + length for i in pred))
        if p != 1 and doc["kind"] == "terms":
            c["separate"] += 1
            c["merged_terms"] += int(p not in pred)
        for j in doc.get("terms", []):
            if not 2 <= j <= length:
                raise ValueError("terms")
            c["attached"] += 1
            c["cut_terms"] += int(p + j - 1 in pred)
        for j, source in doc.get("copy", {}).items():
            if not 1 <= source < int(j) <= length:
                raise ValueError("copy")
            dest = p + int(j) - 1
            c["copies"] += 1
            c["cut_copy"] += int(dest in pred)
            c["linked"] += int(not any(p + source - 1 < i <= dest for i in pred))
            c["copy_exact_packet_doc"] += int(hit)
        p += length
    c.update(
        tp=len(truth & pred),
        fp=len(pred - truth),
        fn=len(truth - pred),
        exact_packet=int(pred == truth),
        review=len(flags),
        found=len(flags & (pred ^ truth)),
    )
    return c, dict(
        proposed=bounds, failed=failures, extra=sorted(pred - truth), missed=sorted(truth - pred)
    )


def rows(path):
    return [json.loads(r) for r in path.read_bytes().splitlines()]


def summarize(s, records, variant):
    if len(records) != len(s["packets"]):
        raise ValueError("packet count")
    result = {}
    for method in (
        ("before", "initial", "after") if "initial" in records[0] else ("before", "after")
    ):
        total = Counter()
        detail = []
        hosts = {}
        for i, (g, r) in enumerate(zip(s["packets"], records), 1):
            if r["packet"] != i or r["variant"] != variant:
                raise ValueError("wrong ordering")
            group = g[1:] + g[:1] if variant == "reordered" else g
            docs = [dict(s["docs"][k], key=k) for k in group]
            c, d = evaluate(docs, r[method])
            total.update(c)
            detail.append(dict(packet=i, **d))
            for doc in docs:
                row = hosts.setdefault(doc.get("host", "old"), Counter())
                row["docs"] += 1
                row["ok"] += int(doc["key"] not in d["failed"])
                if doc["kind"] == "application" and doc["pages"] > 1:
                    row["multi"] += 1
                    row["multi_ok"] += int(doc["key"] not in d["failed"])
        total["f1"] = round(
            2 * total["tp"] / max(1, 2 * total["tp"] + total["fp"] + total["fn"]), 5
        )
        result[method] = dict(total, hosts=hosts, detail=detail)
    a, b = result["before"], result["after"]
    result["checks"] = {
        "more_multi": a.get("multi_exact", 0) < b.get("multi_exact", 0),
        **{k: b.get(k, 0) <= a.get(k, 0) for k in ("cut_copy", "cut_terms", "merged_terms", "fn")},
    }
    return result


def report(folder=R):
    s = spec()
    rs = rows(folder / "test.jsonl")
    rep = rows(folder / "repeat.jsonl")
    orig = rs[0::3]
    if len(rs) != 3 * len(s["packets"]) or any(r["group"] != "new" for r in rs) or orig != rep:
        raise ValueError("incomplete or differing repeat")
    out = {v: summarize(s, rs[j::3], v) for j, v in enumerate(("original", "scan", "reordered"))}
    out["repeated"] = len(rep)
    dev = rows(folder / "dev.jsonl")
    if len(dev) != 25:
        raise ValueError("dev")
    for name, filename, expected in [
        ("kb", "plan", "guard-dev"),
        ("second", "second", "guard-test"),
    ]:
        old = json.loads((HERE / "52" / (filename + ".json")).read_bytes())
        for d in old["docs"].values():
            d["terms"] = [int(i) for i, role in d["roles"].items() if role == "terms"]
        if name == "kb":
            old["docs"]["K087"]["copy"] = {"2": 1, "4": 3}
        subset = [r for r in dev if r["group"] == name]
        stored = [
            r["guarded"] for r in rows(HERE / "52" / (expected + ".jsonl")) if r["shift"] == 0
        ]
        if [r["before"] for r in subset] != stored:
            raise ValueError("stage 52 mismatch")
        out["dev_" + name] = summarize(old, subset, "original")
    marks = rows(folder / "marks.jsonl")
    if len(marks) != 26:
        raise ValueError("stress count")
    for i, v in enumerate(("jpeg", "marks")):
        out[v] = summarize(s, marks[i::2], v)
    rev = rows(folder / "revised-dev.jsonl")
    if len(rev) != 13 or any(
        a["before"] != b["before"] or a["after"] != b["initial"] for a, b in zip(orig, rev)
    ):
        raise ValueError("development replay")
    out["revision_dev"] = summarize(s, rev, "original")
    # Two public packets replayed through the count-only local worker.
    local = json.loads((R / "local-check.json").read_bytes())
    for method in ("before", "after"):
        agg = Counter()
        for group, r in zip(s["packets"][:2], rev[:2]):
            agg.update(evaluate([s["docs"][key] for key in group], r[method])[0])
        if dict(agg) != local[method] or local["registration"] is not False:
            raise ValueError("local check")
    out["local_counts_match"] = True
    raw = (R / "hold.json").read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "0391bfe3c0717e1c860d5b624149557326404adde3d178505cf0aa0f9950e6b4"
    ):
        raise ValueError("changed manifest")
    hold = json.loads(raw)
    ret = rows(folder / "revised-hold.jsonl")
    if len(ret) != 10:
        raise ValueError("hold count")
    for i, v in enumerate(("original", "reordered")):
        d = summarize(hold, ret[i::2], v)
        a, b = d["before"], d["after"]
        d["checks"] = {k: b[k] >= a[k] for k in ("multi_exact", "exact_docs", "linked")} | {
            k: b[k] <= a[k] for k in ("fp", "fn")
        }
        out["hold_" + v] = d
    return out


if __name__ == "__main__":
    print(json.dumps(report(*map(Path, sys.argv[1:])), indent=1))
