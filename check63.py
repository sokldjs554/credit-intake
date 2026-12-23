"""Verify package fingerprints and all saved decisions without model dependencies."""
import hashlib
import json
import sys
from audit63 import R, audit


def check():
    manifest = json.loads((R/"digests.json").read_bytes())
    required = {"plan.json", "protocol.md", "predictions.jsonl", "timing.jsonl",
                "comparison.csv", "boundaries.csv", "documents.csv", "timing.csv",
                "summary.json", "review.csv", "history.csv"}
    if required != set(manifest):
        raise ValueError("missing or unexpected file")
    for name, digest in manifest.items():
        if hashlib.sha256((R/name).read_bytes()).hexdigest() != digest:
            raise ValueError("changed " + name)
    result = audit()
    for name, data in result.items():
        if (R/name).read_bytes() != data.encode():
            raise ValueError("audit mismatch " + name)
    return json.loads(result["summary.json"])


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    result = check()
    print("63단계 · 저장 판정 검산 · OCR 미실행")
    for tag, title in [("dev","62B 회귀"),("dev_jpeg","62B 이미지 회귀"),
                       ("new","별도 기관 원본"),("new_reordered","순서 변경"),
                       ("new_jpeg","이미지 변환"),("aux","보조 원본")]:
        values = result["groups"][tag]
        print(title, values["v63"]["docs"], "부 · 61 → 62B → 63")
        for key, label in [("exact_docs","정확 복원"),("fn","누락"),("fp","과분할"),
                           ("silent","미표시 누락"),("silent_fp","미표시 과분할"),
                           ("review","검수")]:
            print(" ",label, " → ".join(str(values[m][key]) for m in ("v61","v62b","v63")))
    z = result["timings"]["new_paired"]
    print("신규 원본 반복 포함 중앙값(ms)",z["final_ms"]["median"],"→",z["total_ms"]["median"])
    print("교체 기준",result["gates"])
    print("지문·판정·집계 일치 · 자동 등록 없음")
