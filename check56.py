from audit56 import report, times, export, R, json


def main():
    d = report()
    if (
        d != json.loads((R / "summary.json").read_bytes())
        or export() != (R / "boundaries.csv").read_bytes()
    ):
        raise ValueError("changed table")
    for k, label in [
        ("dev", "개발"),
        ("original", "신규 원본"),
        ("reordered", "순서 변경"),
        ("jpeg", "JPEG"),
    ]:
        print(label)
        for m, name in [("before", "55"), ("raw", "56 단독"), ("after", "56 결합")]:
            v = d[k][m]
            print(
                name,
                f"정확 복원 {v['exact_docs']}/{v['docs']} · 다쪽 신청 {v['multi_exact']}/{v['multi']} · 과분할 {v['fp']} · 누락 {v['fn']} · 검수 {v['review']}/{v['review_total']} · 미표시 오류 {v['unflagged']} · F1 {v['f1']:.4f}",
            )
    print("기관 그룹 교차검증 · 분류기 단독")
    for group, c in d["cross"].items():
        print(
            group,
            f"정확 복원 {c['exact_docs']}/{c['docs']} · 다쪽 {c.get('multi_exact',0)}/{c.get('multi',0)}",
        )
    print("원본 사전 조건", d["original"]["checks"])
    print("묶음당 시간 중앙값(ms)", times())
    print("검산 일치 · 저장 결과 재채점 · 자동 등록 없음")


if __name__ == "__main__":
    main()
