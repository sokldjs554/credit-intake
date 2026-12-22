"""통합 검산. ZIP에서 python check52.py 로 실행."""

import json
from audit_guard52 import R, report
from audit52 import load


def main():
    p = R / "52"
    first = load(p / "results.jsonl")
    second = report(*[p / ("guard-" + k + ".jsonl") for k in ("test", "dev", "repeat")])
    for name, computed in [("summary", first), ("guard-summary", second)]:
        if json.loads(json.dumps(computed, allow_nan=False)) != json.loads((p / (name + ".json")).read_text()):
            raise ValueError("summary mismatch: " + name)
    print(
        "별도 실행 일치 · 1차",
        second["first_identical"],
        "묶음 · 2차와 진단",
        second["repeat_identical"],
        "묶음",
    )
    for title, group in [
        ("새 기관", second["original"]),
        ("순서 변경", second["reordered"]),
        ("사본·특약 진단", second["diagnostic_original"]),
        ("수정 후 개발용", second["development"]),
    ]:
        print(title)
        for k in ("pair107", "context", "guarded"):
            r = group[k]
            print(
                f"{k:8}  다쪽 신청 {r['multi_exact']}/{r['multi']}  신청·의뢰 등 {r['broad_hit']}/{r['broad']}  과분할 {r['fp']}  경계 누락 {r['fn']}  묶음 {r['exact']}/{r['packets']}"
            )
    print("1차 사전 조건", first["original"]["checks"])
    print("2차 사전 조건", second["original"]["checks"])
    print("등록 없음 · 합성 병합한 공개 빈 서식")


if __name__ == "__main__":
    main()
