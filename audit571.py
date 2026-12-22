"""Audit a separate follow-up. 57 test documents are now development data."""

from audit57 import R, rows, hashlib, json, check_row, score, sys, Path, median
from stage57.veto import revise


def spec():
    b = (R / "follow.json").read_bytes()
    if (
        hashlib.sha256(b).hexdigest()
        != "9eff934f18ebc2cd3878be1a3e48b88a5fdbd96cff8bcd186c9c65e504c053ab"
    ):
        raise ValueError("follow-up changed")
    return json.loads(b)


import csv, io, math


def check(rec):
    check_row(rec)
    if revise(rec, rec["tags"]) != rec["updated"]:
        raise ValueError("57.1 drift")
    for b, z in zip(rec["before"], rec["updated"], strict=True):
        if (
            z["split"] > b["split"]
            or b["review"]
            and not z["review"]
            or (z["split"] != b["split"] and not z["review"])
        ):
            raise ValueError("unsafe change")
    return dict(rec, extra_ocr_pages=0)


def analyze(records, variant):
    s = spec()
    data = [check(r) for r in records]
    first = score(s, data, variant)
    last = score(s, [dict(r, after=r["updated"]) for r in data], variant)
    a, b = last["before"], last["after"]
    tests = dict(
        more_exact=b["exact_docs"] > a["exact_docs"],
        fewer_cuts=b["fp"] < a["fp"],
        linked=b["linked"] >= a["linked"],
        **{k: b[k] <= a[k] for k in ["cut_terms", "fn", "merged_terms", "unflagged"]},
    )
    return dict(
        before=a,
        initial=first["after"],
        after=b,
        checks=tests,
        passed=all(tests.values()),
    )


def report(folder=R):
    t = rows(folder / "follow.jsonl")
    if len(t) != 16:
        raise ValueError("incomplete comparison")
    return dict(
        original=analyze(t[:8], "original"), reordered=analyze(t[8:], "reordered")
    )


def timing(folder=R):
    t = rows(folder / "follow-ms.jsonl")
    if len(t) != 16 or [(r["packet"], r["variant"]) for r in t] != [
        (r["packet"], r["variant"]) for r in rows(folder / "follow.jsonl")
    ]:
        raise ValueError("timing mismatch")
    out = {}
    for group in ["original", "reordered"]:
        vals = [
            (r["prior_ms"], r["first_ms"], r["total_ms"])
            for r in t
            if r["variant"] == group
        ]
        if len(vals) != 8 or any(
            not (0 < a <= b <= c and math.isfinite(c)) for a, b, c in vals
        ):
            raise ValueError("invalid time")
        out[group] = [round(median(x), 3) for x in zip(*vals)]
    return out


def export(folder=R):
    s = spec()
    f = io.StringIO()
    w = csv.writer(f, lineterminator="\n")
    w.writerow(
        [
            "조건",
            "묶음",
            "시작 후보 쪽",
            "정답",
            "56",
            "57",
            "57.1",
            "검수",
            "관련 공시",
            "57.1 판단",
            "오류",
            "변경",
        ]
    )
    for r in rows(folder / "follow.jsonl"):
        check(r)
        g = s["packets"][r["packet"] - 1]
        if r["variant"] == "reordered":
            g = g[1:] + g[:1]
        p = 1
        truth = set()
        for k in g:
            truth.add(p)
            p += s["docs"][k]["pages"]
        for j, (a, b, c, t) in enumerate(
            zip(r["before"], r["after"], r["updated"], r["tags"], strict=True), 2
        ):
            gold = int(j in truth)
            w.writerow(
                [
                    r["variant"],
                    r["packet"],
                    j,
                    gold,
                    a["split"],
                    b["split"],
                    c["split"],
                    int(c["review"]),
                    t,
                    c["reason"],
                    int(c["split"] != gold),
                    int(c["split"] != a["split"]),
                ]
            )
    return f.getvalue().encode("utf-8-sig")


def verify():
    data = report()
    if (
        data != json.loads((R / "follow-summary.json").read_bytes())
        or export() != (R / "follow.csv").read_bytes()
    ):
        raise ValueError("follow-up mismatch")
    print("57.1 별도 자료 · 19부 122쪽")
    for v, label in [("original", "원본"), ("reordered", "순서 변경")]:
        for k, name in [("before", "56"), ("initial", "57"), ("after", "57.1")]:
            m = data[v][k]
            print(
                label,
                name,
                f"복원 {m['exact_docs']}/{m['docs']} · 과분할 {m['fp']} · 누락 {m['fn']} · 첨부 약관 절단 {m['cut_terms']}/{m['attached']} · 독립 약관 누락 {m['merged_terms']}/{m['separate']} · 검수 {m['review']}/{m['review_total']} · 미표시 오류 {m['unflagged']}",
            )
    print("57.1 원본 기준", data["original"]["checks"])
    print("57.1 원본 전체 조건 충족", data["original"]["passed"])
    print("묶음당 원본 시간 중앙값 ms (56, 57, 57.1)", timing()["original"])


if __name__ == "__main__":
    print(json.dumps(report(*map(Path, sys.argv[1:])), indent=1))
