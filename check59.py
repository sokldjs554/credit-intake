"""Recompute 59 outcomes from stored decisions. No packages or downloads."""

import sys
from audit59 import R, process, hashlib, json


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
    print("59단계 · 저장 판정 재계산 · 모델 미실행")
    for name, title in [
        ("dev_original", "기존"),
        ("test_original", "신규"),
        ("test_original_financial", "신규 금융기관"),
        ("test_reordered", "순환 순서"),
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
