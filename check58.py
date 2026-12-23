"""Offline verification. Run in an extracted copy on Python 3.10+."""

import hashlib, json, sys
from audit58 import R, process, spec, challenge, rows
from stage58.policy import decide


def check():
    for name, digest in json.loads((R / "digests.json").read_bytes()).items():
        if hashlib.sha256((R / name).read_bytes()).hexdigest() != digest:
            raise ValueError("지문 불일치 " + name)
    fit = json.loads((R / "m58.json").read_bytes())
    full = challenge()
    if (len(set(fit["sources"])), fit["pages"], fit["shape"]) != (
        171,
        586,
        [2598, 125],
    ):
        raise ValueError("학습 기록")
    if set(fit["sources"]) & {d["sha256"] for d in full["sources"].values()}:
        raise ValueError("중복")
    if any(d["max_prior"] >= 0.94 for d in full["docs"].values()):
        raise ValueError("유사 문서")
    for r in rows(R / "dev.jsonl"):
        if decide(r) != r["after"]:
            raise ValueError("개발 판정")
    output = process()
    for name, b in output.items():
        if b.encode() != (R / name).read_bytes():
            raise ValueError("재집계 불일치 " + name)
    return json.loads(output["summary.json"])


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    x = check()
    print("58단계 · 저장 판정 검산 · 모델 추론 없음")
    for key, label in [
        ("original_all", "전체"),
        ("original_finance", "처음 보는 금융기관 2곳"),
        ("original_unseen", "미학습 7그룹"),
        ("reordered_all", "순서 변경"),
    ]:
        g = x["groups"][key]
        print(
            label,
            g["prior"]["exact_docs"],
            "→",
            g["after"]["exact_docs"],
            "/",
            g["prior"]["docs"],
        )
    a = x["additional"]
    print(
        "신청서 중간 배치",
        a["middle_prior"],
        "→",
        a["middle_after"],
        "/",
        a["middle_n"],
    )
    print("별도 새 문서", a["new_prior"], "→", a["new_after"], "/", a["new_n"])
    t = x["speed_ms"]
    print("묶음당 중앙값(ms)", t["prior"]["median"], "→", t["after"]["median"])
    print("반복 일치 · 지문 및 CSV 일치 · 자동 등록 없음")
