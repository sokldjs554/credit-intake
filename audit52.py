"""No dependencies, no OCR. Reconstruct metrics from page decisions and original lengths."""

from collections import Counter
from pathlib import Path
import sys, json
from hashlib import sha256

R = Path(__file__).resolve().parent / "records"
METHODS = ("pair71", "pair107", "pair143", "ocr_only", "context")


def score(spec, row, method):
    group = spec["packets"][row["packet"] - 1]
    shift = row["shift"]
    g = group[shift:] + group[:shift]
    edges = {}
    roles = {}
    spans = {}
    p = 1
    for key in g:
        d = spec["docs"][key]
        if p > 1:
            edges[p] = key
        spans[key] = (p, p + d["pages"] - 1)
        for pos, role in d.get("roles", {}).items():
            assert 2 <= int(pos) <= d["pages"]
            roles[p + int(pos) - 1] = role
        p += d["pages"]
    if method.startswith("pair"):
        prob = row["scores"][method]
        if not all(0 <= v <= 1 for v in prob):
            raise ValueError("probability")
        votes = [int(v >= 0.5) for v in prob]
        flags = set()
    else:
        votes = [v["split"] for v in row[method]]
        flags = {i for i, v in enumerate(row[method], 2) if v["review"]}
    if len(votes) != p - 2 or any(v not in (0, 1) for v in votes):
        raise ValueError("missing/invalid decisions")
    predicted = {i for i, v in enumerate(votes, 2) if v}
    tp = predicted & edges.keys()
    fp = predicted - edges.keys()
    fn = edges.keys() - predicted
    bounds = [1] + sorted(predicted) + [p]
    ranges = {(a, b - 1) for a, b in zip(bounds, bounds[1:])}
    c = Counter(
        packets=1,
        exact=int(not fp and not fn),
        tp=len(tp),
        fp=len(fp),
        fn=len(fn),
        pages=p - 1,
        docs=len(g),
        flagged=len(flags),
        flagged_errors=len(flags & (fp | fn)),
    )
    for k, span in spans.items():
        d = spec["docs"][k]
        hit = int(span in ranges)
        c["ranges"] += hit
        kind = d.get("kind", "application" if "신청" in d["title"] else "other")
        if kind == "application" and d["pages"] >= 2:
            c["multi"] += 1
            c["multi_exact"] += hit
            c["multi_uncut"] += int(not any(span[0] < v <= span[1] for v in fp))
    for kind in ("terms", "copy", "agreement"):
        internal = {i for i, r in roles.items() if r == kind}
        separate = {i for i, k in edges.items() if spec["docs"][k].get("kind") == kind}
        c[kind + "_n"] += len(internal)
        c[kind + "_fp"] += len(internal & fp)
        c[kind + "_separate"] += len(separate)
        c[kind + "_fn"] += len(separate & fn)
    return c, dict(packet=row["packet"], ranges=sorted(ranges), extra=sorted(fp), missed=sorted(fn))


def audit(rows, spec, shift):
    selected = [row for row in rows if row["shift"] == shift]
    if [r["packet"] for r in selected] != list(range(1, len(spec["packets"]) + 1)):
        raise ValueError("missing or repeated packet")
    result = {}
    for method in METHODS:
        c = Counter()
        detail = []
        for row in selected:
            count, d = score(spec, row, method)
            c.update(count)
            detail.append(d)
        c["f1"] = round(2 * c["tp"] / max(1, 2 * c["tp"] + c["fp"] + c["fn"]), 5)
        result[method] = dict(c, detail=detail)
    a, b = result["pair107"], result["context"]
    result["checks"] = dict(
        more_multi=b["multi_exact"] > a["multi_exact"],
        fewer_false_cuts=b["terms_fp"] + b["copy_fp"] < a["terms_fp"] + a["copy_fp"],
        misses_not_increased=b["fn"] <= a["fn"],
    )
    return result


def load(path, dev=False):
    raw = (R / ("51" if dev else "52") / "plan.json").read_bytes()
    if (
        not dev
        and sha256(raw).hexdigest()
        != "fe076b669c75e092db42288fda43b874c5eb93ddd3345ac7e6bd32940470854e"
    ):
        raise ValueError("plan fingerprint")
    spec = json.loads(raw)
    rows = [json.loads(s) for s in path.read_text().splitlines()]
    if len(rows) != len(spec["packets"]) * (1 if dev else 2):
        raise ValueError("incomplete run")
    report = {"original": audit(rows, spec, 0)}
    if not dev:
        report["reordered"] = audit(rows, spec, 1)
        report["max_history"] = max(r["max_history"] for r in rows)
    return report


if __name__ == "__main__":
    print(
        json.dumps(
            load(
                Path(sys.argv[1]) if len(sys.argv) > 1 else R / "52/results.jsonl",
                "--dev" in sys.argv,
            ),
            indent=1,
        )
    )
