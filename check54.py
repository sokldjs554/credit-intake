from audit54 import report, export, R, json


def main():
    d = report()
    if (
        d != json.loads((R / "summary.json").read_bytes())
        or export() != (R / "boundaries.csv").read_bytes()
    ):
        raise ValueError("saved totals or CSV changed")
    for k, name in [
        ("dev", "개발 37부"),
        ("dev2", "개발 15부"),
        ("original", "신규 원래 순서"),
        ("reordered", "순서 변경"),
        ("jpeg", "JPEG 변환"),
    ]:
        print(name)
        for m, label in [("before", "53.1"), ("after", "54")]:
            a = d[k][m]
            print(
                label,
                f"전체 {a['exact_docs']}/{a['docs']} 다쪽 신청서 {a['multi_exact']}/{a['multi']} 사본 연결 {a['linked']}/{a['copies']} 과분할 {a['fp']} 누락 {a['fn']} 검수 {a['review']}/{a['review_total']} 표시 없는 오류 {a['unflagged']}",
            )
    for r in d["original"]["after"]["detail"]:
        print("묶음", r["packet"], r["proposed"], "과분할", r["extra"], "누락", r["missed"])
    print("사전 조건", d["original"]["checks"])
    print("검산 일치 · 저장 기록 재채점 · 추론 및 자동 등록 없음")


if __name__ == "__main__":
    main()
