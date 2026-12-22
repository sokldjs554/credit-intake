"""Recalculate all counts with the standard library."""

from pathlib import Path
import json, hashlib

R = Path(__file__).resolve().parent / "records/57"


def spec():
    raw = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "9138fdcb9da94cf39a712aab32fa75f29f903218ad0bec8c76cd43133069cac1"
    ):
        raise ValueError("manifest changed")
    return json.loads(raw)


from audit56 import cross, rows, score, spec as earlier, R as prior
from stage56.decision import decide as old_decide
from stage57.policy import decide
from statistics import median
import csv, io, sys, math


def check_row(r):
    if (
        "legacy" in r
        and old_decide(r["legacy"], r["prior"], r["weak"])[1] != r["before"]
    ):
        raise ValueError("baseline mismatch")
    if decide(r["before"], r["scores"], r["evidence"]) != r["after"]:
        raise ValueError("new decisions mismatch")
    return dict(r, extra_ocr_pages=0)


def compare(s, plans, variant):
    r = score(s, [check_row(z) for z in plans], variant)
    for method in ("before", "after"):
        m = r[method]
        failed = {k for d in m["detail"] for k in d["failed"]}
        for tag, keys in [
            ("claims", [k for k, d in s["docs"].items() if d["kind"] == "claim"]),
            (
                "new_sites",
                [k for i in s.get("unseen_packets", []) for k in s["packets"][i - 1]],
            ),
        ]:
            m[tag] = dict(exact=sum(k not in failed for k in keys), total=len(keys))
    b, a = r["before"], r["after"]
    r["checks"] = dict(
        more_exact=a["exact_docs"] > b["exact_docs"],
        sites=a["new_sites"]["exact"] >= b["new_sites"]["exact"],
        fewer_attachment_cuts=a["cut_terms"] < b["cut_terms"],
        **{k: a[k] <= b[k] for k in ["merged_terms", "fp", "fn", "unflagged"]}
    )
    r["passed"] = all(r["checks"].values())
    r.pop("extra_ocr_pages")
    return r


def report(folder=R):
    plan = spec()
    test = rows(folder / "test.jsonl")
    if len(test) != 24 or test[::3] != rows(folder / "repeat.jsonl"):
        raise ValueError("incomplete or changed replay")
    fit = json.loads((folder / "test-fit.json").read_bytes())
    if (
        fit != json.loads((folder / "repeat-fit.json").read_bytes())
        or fit["new"]["docs"] != 134
    ):
        raise ValueError("training drift")
    if (
        fit["prior"]["models"]
        != json.loads((prior / "training-test.json").read_bytes())["models"]
    ):
        raise ValueError("prior model changed")
    old, new = [rows(p / "cross.jsonl") for p in (prior, folder)]
    if [(r["group"], r["documents"]) for r in old] != [
        (r["group"], r["documents"]) for r in new
    ]:
        raise ValueError("different test folds")
    dev = rows(folder / "dev.jsonl")
    if [r["before"] for r in dev] != [r["after"] for r in rows(prior / "repeat.jsonl")]:
        raise ValueError("development baseline drift")
    result = dict(
        cross56=cross(old), cross57=cross(new), dev=compare(earlier(), dev, "original")
    )
    variants = rows(folder / "ablation.jsonl")
    result["ablation"] = {}
    for k in ["base_plain", "base_balanced", "layout_plain", "layout_balanced"]:
        alt = []
        for v, r in zip(variants, new, strict=True):
            if v["group"] != r["group"] or (
                k == "layout_balanced" and v[k] != r["scores"]
            ):
                raise ValueError("ablation group or replay mismatch")
            alt.append(dict(r, scores=v[k]))
        result["ablation"][k] = sum(c["exact_docs"] for c in cross(alt).values())
    for i, k in enumerate(["original", "reordered", "jpeg"]):
        result[k] = compare(plan, test[i::3], k)
    return result


def durations(row):
    # In 06210be both clocks used the same start. Preserve that log verbatim.
    if ('total_ms' in row)==('extra_ms' in row):
        raise ValueError('ambiguous end clock')
    total=row['total_ms'] if 'total_ms' in row else row['extra_ms']
    return row['prior_ms'],total-row['prior_ms'],total


def timing(folder=R):
    out = {}
    for name in ["test", "repeat"]:
        t = rows(folder / (name + "-ms.jsonl"))
        if [(r["packet"], r["variant"]) for r in t] != [
            (r["packet"], r["variant"]) for r in rows(folder / (name + ".jsonl"))
        ]:
            raise ValueError("time ordering")
        for variant in sorted({r["variant"] for r in t}):
            a = [durations(r) for r in t if r["variant"] == variant]
            if len(a) != 8 or not all(
                math.isfinite(v) and v > 0 for pair in a for v in pair
            ):
                raise ValueError("time measurement")
            out[name + "-" + variant] = [
                round(median(x), 3) for x in zip(*a)
            ]
    return out


def export(folder=R):
    s = spec()
    stream = io.StringIO()
    w = csv.writer(stream, lineterminator="\n")
    w.writerow(
        [
            "조건",
            "묶음",
            "시작 후보 쪽",
            "정답",
            "56",
            "57",
            "56 검수",
            "57 검수",
            "57 점수",
            "근거",
            "검수 사유",
            "오류",
            "미표시",
            "자료",
        ]
    )
    for r in rows(folder / "test.jsonl"):
        check_row(r)
        i = r["packet"]
        g = s["packets"][i - 1]
        if r["variant"] == "reordered":
            g = g[1:] + g[:1]
        p = 1
        truth = set()
        for k in g:
            truth.add(p)
            p += s["docs"][k]["pages"]
        for j, (a, b, q) in enumerate(
            zip(r["before"], r["after"], r["scores"], strict=True), 2
        ):
            t = int(j in truth)
            err = t != b["split"]
            w.writerow(
                [
                    r["variant"],
                    i,
                    j,
                    t,
                    a["split"],
                    b["split"],
                    int(a["review"]),
                    int(b["review"]),
                    q,
                    b["reason"],
                    "|".join(b["flags"]),
                    ("누락" if t else "과분할") if err else "",
                    int(err and not b["review"]),
                    "신규 사이트" if i in s["unseen_packets"] else "기존 사이트",
                ]
            )
    return stream.getvalue().encode("utf-8-sig")


if __name__ == "__main__":
    print(json.dumps(report(*map(Path, sys.argv[1:])), indent=1))
