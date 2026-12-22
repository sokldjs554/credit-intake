"""Independent recount of frozen start/end annotations. Standard library only."""

from pathlib import Path
from collections import Counter
import json
import random
import sys
from hashlib import sha256

ROOT = Path(__file__).resolve().parent / "records/51"
METHODS = ["visual", "combined", "pair71", "pair107"]
VARIANTS = ["original", "jpeg35", "order"]


def boundaries(steps):
    points = [1] + [j for j, v in enumerate(steps, 2) if v] + [len(steps) + 2]
    return {(a, b - 1) for a, b in zip(points, points[1:])}


def reference(spec, i, variant):
    group = spec["packets"][i - 1]
    if variant == "order":
        group = group[1:] + group[:1]
    docs = spec["docs"]
    pos = 1
    truth = {}
    applications = set()
    for k in group:
        end = pos + docs[k]["pages"] - 1
        truth[(pos, end)] = k
        if "신청" in docs[k]["title"]:
            applications.add((pos, end))
        pos = end + 1
    return truth, applications, pos - 1


def score(row, spec, method):
    truth, applications, n = reference(spec, row["packet"], row["variant"])
    bits = row["votes"][method]
    if len(bits) != n - 1 or set(bits) - {0, 1} or row["registration"] is not False:
        raise ValueError("invalid predictions")
    if method.startswith("pair"):
        vals = row["scores"][method]
        if len(vals) != len(bits) or any(
            not 0 <= x <= 1 or (abs(x - 0.5) > 1e-7 and (x >= 0.5) != b) for x, b in zip(vals, bits)
        ):
            raise ValueError("inconsistent scores")
    found = boundaries(bits)
    true = {p for p, _ in truth} - {1}
    pred = {p for p, _ in found} - {1}
    errors = true ^ pred
    flags = set(row["review"])
    multi = {span for span in applications if span[0] < span[1]}
    return Counter(
        multi_count=len(multi),
        multi_matched=len(multi & found),
        packets=1,
        pages=n,
        tp=len(true & pred),
        fp=len(pred - true),
        fn=len(true - pred),
        exact=int(pred == true),
        documents=len(truth),
        proposed=len(found),
        ranges=len(found & truth.keys()),
        applications=len(applications),
        matched=len(found & applications),
        flagged=len(flags),
        flagged_errors=len(flags & errors),
    )


def f1(c):
    den = 2 * c["tp"] + c["fp"] + c["fn"]
    return 2 * c["tp"] / den if den else 0


def summarize(items):
    total = Counter()
    for item in items:
        total.update(item)
    return dict(
        total,
        f1=round(f1(total), 5),
        precision=round(total["ranges"] / total["proposed"], 5),
        recall=round(total["ranges"] / total["documents"], 5),
    )


def paired_interval(before, after):
    rng = random.Random(51)
    diffs = []
    for _ in range(5000):
        idx = rng.choices(range(len(before)), k=len(before))

        def value(rows):
            return f1({key: sum(rows[j][key] for j in idx) for key in ["tp", "fp", "fn"]})

        diffs.append(100 * (value(after) - value(before)))
    diffs.sort()
    return [round(diffs[i], 3) for i in [124, 4874]]


def recount(path):
    raw = (ROOT / "plan.json").read_bytes()
    if (
        sha256(raw).hexdigest()
        != "9823bfc53215c952c70729630e4e697f0edae2c261230d08ef0f22a795e9b3e5"
    ):
        raise ValueError("wrong plan")
    spec = json.loads(raw)
    rows = list(map(json.loads, path.read_text().splitlines()))
    if [(r["variant"], r["packet"]) for r in rows] != [
        (v, i) for v in VARIANTS for i in range(1, 13)
    ]:
        raise ValueError("incomplete logs")
    result = {}
    for v in VARIANTS:
        group = [r for r in rows if r["variant"] == v]
        metrics = {m: [score(r, spec, m) for r in group] for m in METHODS}
        result[v] = {m: summarize(scores) for m, scores in metrics.items()}
        if v == "original":
            result["interval_pp"] = paired_interval(metrics["combined"], metrics["pair107"])
            for institution, ix in [("Citi", slice(0, 8)), ("AIA", slice(8, None))]:
                result[institution] = {m: summarize(scores[ix]) for m, scores in metrics.items()}
            failures = []
            for r in group:
                truth, apps, n = reference(spec, r["packet"], v)
                for m in ["combined", "pair107"]:
                    found = boundaries(r["votes"][m])
                    starts = {p for p, _ in truth}
                    pred = {p for p, _ in found}
                    for p in sorted(starts ^ pred):
                        key = next(k for (a, b), k in truth.items() if a <= p <= b)
                        failures.append(
                            dict(
                                packet=r["packet"],
                                method=m,
                                page=p,
                                form=key,
                                error="missed" if p in starts else "extra",
                                flagged=p in r["review"],
                            )
                        )
            result["failures"] = failures
    before, after = [result["original"][m] for m in ("combined", "pair107")]
    result["met"] = bool(
        after["exact"] > before["exact"]
        and after["f1"] > before["f1"]
        and after["matched"] >= before["matched"]
    )
    repeat = path.with_name("repeat.jsonl")
    if repeat.exists():
        checks = list(map(json.loads, repeat.read_text().splitlines()))
        if len(checks) != 12:
            raise ValueError("incomplete repeat")
        for first, second in zip(rows[:12], checks, strict=True):
            if not (
                first["packet"] == second["packet"]
                and not second["registration"]
                and second["status"] == "review"
                and set(map(tuple, second["proposed_ranges"]))
                == boundaries(first["votes"]["pair107"])
                and set(map(tuple, second["before"])) == boundaries(first["votes"]["combined"])
                and first["review"] == second["check_pages"]
                and first["scores"]["pair107"] == second["scores"]
            ):
                raise ValueError("replay mismatch")
        result["repeat_exact"] = len(checks)
    return result


if __name__ == "__main__":
    print(
        json.dumps(
            recount(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results.jsonl"), indent=2
        )
    )
