"""Offline audit. Python 3.10+; no Torch, OCR, download or model needed."""

from audit57 import R, report, timing, export, json


def main():
    d = report()
    if (
        d != json.loads((R / "summary.json").read_bytes())
        or export() != (R / "boundaries.csv").read_bytes()
    ):
        raise SystemExit("검산 불일치 · 원시 결과, 요약, CSV 버전을 확인하세요.")
    print("57단계 · 저장된 판정 재채점 · 실제 추론 없음")
    for key, title in [
        ("original", "신규 원본"),
        ("reordered", "순서 변경"),
        ("jpeg", "JPEG"),
        ("dev", "개발 자료"),
    ]:
        print(title)
        for tag, name in [("before", "56"), ("after", "57")]:
            v = d[key][tag]
            print(
                name,
                f"정확 복원 {v['exact_docs']}/{v['docs']} · 다쪽 신청 {v['multi_exact']}/{v['multi']} · 과분할 {v['fp']} · 누락 {v['fn']} · 검수 {v['review']}/{v['review_total']} · 미표시 오류 {v['unflagged']} · F1 {v['f1']:.4f}",
            )
            if key == "original":
                print(
                    "  신규 사이트",
                    v["new_sites"],
                    "· 청구서",
                    v["claims"],
                    f"· 첨부 약관 절단 {v['cut_terms']}/{v['attached']} · 독립 약관 누락 {v['merged_terms']}/{v['separate']}",
                )
    for key in ("cross56", "cross57"):
        print(
            "개발용 기관 교차검증",
            key,
            sum(v["exact_docs"] for v in d[key].values()),
            "/ 171",
        )
    print("개발용 요인별 복원", d["ablation"])
    print("사전 기준", d["original"]["checks"])
    print("원본 전체 조건 충족", d["original"]["passed"])
    print("원본 묶음 중앙값 ms (56, 추가, 57)", timing()["test-original"])
    print("재학습 및 원본 반복 결과 일치 · 자동 등록 없음")


if __name__ == "__main__":
    main()
    from audit571 import verify

    verify()
