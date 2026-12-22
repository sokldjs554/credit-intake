"""Independent rescore of round two, including unscored-as-new issuer repeats."""

import json, sys
from pathlib import Path
from collections import Counter
from hashlib import sha256
from audit52 import R, score


def rescore(rows, s, indices, shift):
    selected = [r for r in rows if r["packet"] in indices and r["shift"] == shift]
    if [r["packet"] for r in selected] != list(indices):
        raise ValueError("missing or repeated rows")
    summary = {}
    for m in ["pair107", "context", "guarded"]:
        c = Counter()
        detail = []
        for r in selected:
            count, d = score(s, r, m)
            c.update(count)
            g = s["packets"][r["packet"] - 1]
            pos = 1
            d["multi_hits"] = {}
            for k in g[shift:] + g[:shift]:
                doc = s["docs"][k]
                n = doc["pages"]
                if n >= 2 and doc["kind"] in ("request", "application"):
                    hit = (pos, pos + n - 1) in d["ranges"]
                    d["multi_hits"][k] = hit
                    c["broad"] += 1
                    c["broad_hit"] += int(hit)
                for j, role in doc["roles"].items():
                    if role == "rider":
                        c["riders"] += 1
                        c["rider_fp"] += int(pos + int(j) - 1 in d["extra"])
                pos += n
            detail.append(d)
        c["f1"] = round(2 * c["tp"] / max(1, 2 * c["tp"] + c["fp"] + c["fn"]), 5)
        summary[m] = dict(c, detail=detail)
    a, b = summary["pair107"], summary["guarded"]
    summary["checks"] = dict(
        more_broad=b["broad_hit"] > a["broad_hit"],
        misses_not_increased=b["fn"] <= a["fn"],
        cuts_not_increased=b["fp"] <= a["fp"],
    )
    return summary


def read(p):
    return [json.loads(x) for x in p.read_text().splitlines()]


def check(rows, repeats, key):
    original = [r for r in rows if not r["shift"]]
    if len(repeats) != len(original):
        raise ValueError("missing repeats")
    for r, b in zip(original, repeats):

        def spans(cuts):
            starts = [1] + [i for i, v in enumerate(cuts, 2) if v]
            return [[a, b - 1] for a, b in zip(starts, starts[1:] + [len(cuts) + 2])]

        if (
            r["packet"] != b["packet"]
            or b["registration"] is not False
            or b["status"] != "review"
            or r[key] != b["decisions"]
            or b["before"] != spans([s >= 0.5 for s in r["scores"]["pair107"]])
            or b["proposed_ranges"] != spans([v["split"] for v in r[key]])
            or b["check_pages"] != [i for i, v in enumerate(r[key], 2) if v["review"]]
        ):
            raise ValueError("repeat mismatch")
    return len(original)


def report(test, dev, repeat):
    raw = (R / "52/second.json").read_bytes()
    if (
        sha256(raw).hexdigest()
        != "b5322e8b67212ab603043732108899d17613ce47f5a0c563b08237f7baa88134"
    ):
        raise ValueError("source")
    s = json.loads(raw)
    a = read(test)
    if len(a) != 24:
        raise ValueError("expected 24 runs")
    out = {}
    for j, name in enumerate(("original", "reordered")):
        out[name] = rescore(a, s, range(1, 11), j)
        out["diagnostic_" + name] = rescore(a, s, range(11, 13), j)
    out["development"] = rescore(
        read(dev), json.loads((R / "52/plan.json").read_bytes()), range(1, 14), 0
    )
    out["repeat_identical"] = check(a, read(repeat), "guarded")
    out["first_identical"] = check(
        read(R / "52/results.jsonl"), read(R / "52/repeat.jsonl"), "context"
    )
    return out


if __name__ == "__main__":
    paths = list(map(Path, sys.argv[1:])) or [
        R / ("52/guard-" + k + ".jsonl") for k in ("test", "dev", "repeat")
    ]
    print(json.dumps(report(*paths), indent=1))
