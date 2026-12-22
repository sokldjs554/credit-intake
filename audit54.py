"""Pure Python re-scoring of saved proposals; not an inference entry point."""

import json, hashlib
from pathlib import Path
from audit53 import rows, summarize, R as PREV, spec as dev1

R = PREV.parent / "54"


def spec():
    raw = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "74148bc191c299f7e49003d3eafcee720ec033281fe4074c4132ff34635e01f6"
    ):
        raise ValueError("manifest changed")
    return json.loads(raw)


def score(s, records, variant):
    r = summarize(s, records, variant)
    for method in ("before", "after"):
        m = r[method]
        m["unflagged"] = m["fp"] + m["fn"] - m["found"]
        m["silent_misses"] = sum(
            not row[method][i - 2]["review"]
            for row, d in zip(records, m["detail"], strict=True)
            for i in d["missed"]
        )
        m["review_total"] = m["pages"] - m["packets"]
    a, b = r["before"], r["after"]
    r["checks"] = {"more_multi": b.get("multi_exact", 0) > a.get("multi_exact", 0)}
    for k in ("exact_docs", "linked"):
        r["checks"][k] = b.get(k, 0) >= a.get(k, 0)
    for k in ("fn", "fp", "cut_terms", "merged_terms", "unflagged"):
        r["checks"][k] = b.get(k, 0) <= a.get(k, 0)
    r["all_errors_flagged"] = not b["unflagged"]
    r["extra_ocr_pages"] = sum(row["extra_ocr_pages"] for row in records)
    return r


def report(folder=R):
    s = spec()
    a = rows(folder / "test.jsonl")
    rep = rows(folder / "repeat.jsonl")
    if len(a) != 3 * len(s["packets"]) or a[::3] != rep or any(x["group"] != "new" for x in a):
        raise ValueError("test or repeat mismatch")
    out = {v: score(s, a[i::3], v) for i, v in enumerate(("original", "reordered", "jpeg"))}
    out["repeated"] = len(rep)
    dev = rows(folder / "dev.jsonl")
    if len(dev) != 18:
        raise ValueError("dev size")
    for x, k, d in [
        ("dev", "dev", dev1()),
        ("dev2", "hold", json.loads((PREV / "hold.json").read_bytes())),
    ]:
        subset = [r for r in dev if r["group"] == x]
        expected = [
            r["after"] for r in rows(PREV / f"revised-{k}.jsonl") if r["variant"] == "original"
        ]
        if [r["before"] for r in subset] != expected:
            raise ValueError("53.1 changed")
        out[x] = score(d, subset, "original")
    return out


def export(folder=R):
    import csv, io

    s = spec()
    stream = io.StringIO()
    w = csv.writer(stream, lineterminator="\n")
    w.writerow(
        [
            "조건",
            "묶음",
            "다음 쪽",
            "정답 분리",
            "53.1 분리",
            "54 분리",
            "53.1 검수",
            "54 검수",
            "54 이유",
            "54 판정",
            "검수 없는 오류",
            "검수 사유",
        ]
    )
    for r in rows(folder / "test.jsonl"):
        g = s["packets"][r["packet"] - 1]
        if r["variant"] == "reordered":
            g = g[1:] + g[:1]
        p = 1
        starts = set()
        for k in g:
            starts.add(p)
            p += s["docs"][k]["pages"]
        for i, (a, b) in enumerate(zip(r["before"], r["after"], strict=True), 2):
            t = int(i in starts)
            w.writerow(
                [
                    r["variant"],
                    r["packet"],
                    i,
                    t,
                    a["split"],
                    b["split"],
                    int(a["review"]),
                    int(b["review"]),
                    b["reason"],
                    "일치" if b["split"] == t else "과분할" if b["split"] else "누락",
                    int(t != b["split"] and not b["review"]),
                    "|".join(b["flags"]),
                ]
            )
    return stream.getvalue().encode("utf-8-sig")


if __name__ == "__main__":
    import sys

    print(json.dumps(report(*map(Path, sys.argv[1:])), indent=1))
