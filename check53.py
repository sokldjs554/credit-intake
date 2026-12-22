"""Offline verification using only the Python standard library."""

import csv, io
from audit53 import report, R, json, rows


def export():
    s = json.loads((R / "hold.json").read_bytes())
    records = rows(R / "revised-hold.jsonl")
    stream = io.StringIO()
    w = csv.writer(stream, lineterminator="\n")
    w.writerow(
        [
            "순서",
            "묶음",
            "앞쪽",
            "다음쪽",
            "정답 분리",
            "52 분리",
            "53 분리",
            "53.1 분리",
            "53.1 이유",
            "53.1 검수",
            "53.1 정오",
        ]
    )
    for r in records:
        group = s["packets"][r["packet"] - 1]
        if r["variant"] == "reordered":
            group = group[1:] + group[:1]
        start = 1
        truth = set()
        for key in group:
            truth.add(start)
            start += s["docs"][key]["pages"]
        for page, (a, b, c) in enumerate(
            zip(r["before"], r["initial"], r["after"], strict=True), 2
        ):
            t = int(page in truth)
            w.writerow(
                [
                    r["variant"],
                    r["packet"],
                    page - 1,
                    page,
                    t,
                    a["split"],
                    b["split"],
                    c["split"],
                    c["reason"],
                    int(c["review"]),
                    "일치" if c["split"] == t else "과분할" if c["split"] else "누락",
                ]
            )
    return stream.getvalue().encode("utf-8-sig")


def main():
    data = report()
    if json.loads((R / "summary.json").read_bytes()) != data:
        raise ValueError("summary mismatch")
    if (R / "boundaries.csv").read_bytes() != export():
        raise ValueError("boundary mismatch")
    print("52단계 기준 판정 일치 · 53단계 재실행 일치", data["repeated"], "묶음")
    for k, caption in [
        ("original", "첫 시험"),
        ("revision_dev", "수정 후 개발용"),
        ("hold_original", "추가 원본"),
        ("hold_reordered", "추가 순서 변경"),
    ]:
        print(caption)
        for mode, label in [
            ("before", "52"),
            ("initial", "53"),
            ("after", "53.1" if "initial" in data[k] else "53"),
        ]:
            if mode not in data[k]:
                continue
            r = data[k][mode]
            terms = f"{r['cut_terms']}/{r['attached']}" if r.get("attached") else "표본 없음"
            print(
                f"{label:5} 다쪽 신청 {r['multi_exact']}/{r['multi']}  전체 {r['exact_docs']}/{r['docs']}  사본 절단 {r['cut_copy']}/{r['copies']}  첨부 약관 절단 {terms}  독립 약관 누락 {r['merged_terms']}/{r['separate']}  과분할 {r['fp']}  누락 {r['fn']}"
            )
    for d in data["hold_original"]["after"]["detail"]:
        print("묶음", d["packet"], "53.1", d["proposed"], "과분할", d["extra"], "누락", d["missed"])
    print("첫 시험 조건", data["original"]["checks"])
    print("추가 시험 비악화 조건", data["hold_original"]["checks"])
    print("검산 일치 · 저장된 결과 재채점 · 모델 실행 없음")


if __name__ == "__main__":
    main()
