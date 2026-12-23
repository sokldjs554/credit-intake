"""Recompute 62 outcomes from stored decisions. No packages or downloads."""

import sys
from audit62 import R, process, hashlib, json


def check():
    for name, digest in json.loads((R / "digests.json").read_bytes()).items():
        if hashlib.sha256((R / name).read_bytes()).hexdigest() != digest:
            raise ValueError("changed " + name)
    output = process()
    for name, data in output.items():
        if (R / name).read_bytes() != data.encode():
            raise ValueError("mismatch " + name)
    return json.loads(output["summary.json"])


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    result = check()
    print("62A · 저장 판정 재계산 · 모델 미실행")
    for name, title in [
        ("dev", "기존"),
        ("original", "신규"),
        ("original_bank", "은행"),
        ("original_insurance", "보험·공제"),
        ("jpeg_insurance", "이미지 보험·공제"),
        ("jpeg", "이미지 변환"),
        ("reordered", "순환 순서"),
    ]:
        g = result["groups"][name]
        a, b = g["before"], g["after"]
        print(
            title,
            "정확 복원",
            a["exact_docs"],
            "→",
            b["exact_docs"],
            "/",
            a["docs"],
            "누락",
            a["fn"],
            "→",
            b["fn"],
            "미표시 누락",
            a["silent"],
            "→",
            b["silent"],
            "검수",
            a["review"],
            "→",
            b["review"],
        )
    print("반복 판정 및 결과표 일치 · 자동 등록 없음")


def check_second():
    from audit62b import R as directory, aggregate

    for name, digest in json.loads((directory / "digests.json").read_bytes()).items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != digest:
            raise ValueError("changed B " + name)
    out = aggregate()
    for name, content in out.items():
        if (directory / name).read_bytes() != content.encode():
            raise ValueError("mismatch B " + name)
    return json.loads(out["summary.json"])


if __name__ == "__main__":
    result = check_second()
    print("62B · 독립 평가 및 회귀 검산")
    for tag, name in [
        ("reg_dev", "61 회귀"),
        ("reg_original", "62A 회귀"),
        ("original_bank", "새 은행 서식"),
        ("original_claim", "추가 보험"),
        ("original", "2차 전체"),
        ("jpeg", "2차 이미지"),
    ]:
        v = result["groups"][tag]
        print(
            name,
            "총",
            v["base"]["docs"],
            "부 · 61 → 62B",
            " / ".join(
                f"{label} {v['base'][k]} → {v['b'][k]}"
                for k, label in [
                    ("exact_docs", "정확 복원"),
                    ("review", "검수"),
                    ("fn", "누락"),
                    ("fp", "과분할"),
                    ("silent", "미표시 누락"),
                    ("silent_fp", "미표시 과분할"),
                ]
            ),
        )
