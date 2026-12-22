from pathlib import Path
from audit54 import R as PREV, rows, score, hashlib, json, spec as previous

R = PREV.parent / "55"


def spec():
    raw = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "188401dc08d1635ab4e0f9c93c22c02df4bba5d2f01183ac3b211439dc071d97"
    ):
        raise ValueError("55 manifest changed")
    return json.loads(raw)


def compare(s, items, variant):
    full = score(s, items, variant)
    alt = score(s, [dict(r, before=r["middle"]) for r in items], variant)
    full["middle"] = alt["before"]
    full["checks_vs54"] = alt["checks"]
    if any(not a["review"] and a["split"] for r in items for a in r["after"]):
        raise ValueError("unchecked start")
    return full


def report(folder=R):
    s = spec()
    rs = rows(folder / "test.jsonl")
    if (
        len(rs) != 12
        or rows(folder / "repeat.jsonl") != rs[::3]
        or any(r["group"] != "new" for r in rs)
    ):
        raise ValueError("new or repeat")
    out = {"repeated": 4}
    for j, v in enumerate(("original", "reordered", "jpeg")):
        items = rs[j::3]
        if [r["packet"] for r in items] != [1, 2, 3, 4]:
            raise ValueError("packet order")
        # Exclude the whole possible revision packet including boundaries touching its neighbours.
        new = compare(
            dict(s, packets=s["packets"][1:]),
            [dict(r, packet=r["packet"] - 1) for r in items[1:]],
            v,
        )
        for m in ("before", "middle", "after"):
            for t in new[m]["detail"]:
                t["packet"] += 1
        out[v] = new
        out["versions_" + v] = compare(dict(s, packets=s["packets"][:1]), items[:1], v)
    dev = rows(folder / "dev.jsonl")
    last = rows(PREV / "repeat.jsonl")
    for r, p in zip(dev, last, strict=True):
        if r["before"] != p["before"] or r["middle"] != p["after"] or r["group"] != "dev":
            raise ValueError("54 replay mismatch")
    out["dev"] = compare(previous(), dev, "original")
    return out


def export(folder=R):
    import csv, io

    stream = io.StringIO()
    w = csv.writer(stream, lineterminator="\n")
    w.writerow(
        [
            "구분",
            "조건",
            "묶음",
            "다음 쪽",
            "정답",
            "53.1",
            "54",
            "55",
            "53.1 검수",
            "54 검수",
            "55 검수",
            "55 이유",
            "55 판정",
            "미표시 오류",
        ]
    )
    s = spec()
    for r in rows(folder / "test.jsonl"):
        g = s["packets"][r["packet"] - 1]
        if r["variant"] == "reordered":
            g = g[1:] + g[:1]
        p = 1
        truth = set()
        for k in g:
            truth.add(p)
            p += s["docs"][k]["pages"]
        for i, dec in enumerate(zip(r["before"], r["middle"], r["after"], strict=True), 2):
            t = int(i in truth)
            b = dec[-1]
            w.writerow(
                [
                    "참고" if r["packet"] == 1 else "주 평가",
                    r["variant"],
                    r["packet"],
                    i,
                    t,
                    *[x["split"] for x in dec],
                    *[int(x["review"]) for x in dec],
                    b["reason"],
                    "일치" if b["split"] == t else "과분할" if b["split"] else "누락",
                    int(t != b["split"] and not b["review"]),
                ]
            )
    return stream.getvalue().encode("utf-8-sig")


if __name__ == "__main__":
    import sys

    print(json.dumps(report(*map(Path, sys.argv[1:])), indent=1))
