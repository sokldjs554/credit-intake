from review55 import ceiling
import audit54, audit55, json


def verify(module):
    d = module.report()
    if (
        d != json.loads((module.R / "summary.json").read_bytes())
        or module.export() != (module.R / "boundaries.csv").read_bytes()
    ):
        raise ValueError("report differs")
    return d


def main():
    verify(audit54)
    d = verify(audit55)
    if ceiling() != json.loads((audit55.R / "ceiling.json").read_bytes()):
        raise ValueError("ceiling mismatch")
    print("54·55 저장 기록 재채점 · 모델 실행 없음")
    for k, title in [
        ("dev", "54 자료 재실행"),
        ("original", "55 주 평가"),
        ("reordered", "순서 변경"),
        ("jpeg", "JPEG 변환"),
        ("versions_original", "참고용 1번 묶음"),
    ]:
        print(title)
        for m, v in [("before", "53.1"), ("middle", "54"), ("after", "55")]:
            a = d[k][m]
            print(
                v,
                f"전체 {a['exact_docs']}/{a['docs']} 다쪽 {a['multi_exact']}/{a['multi']} 과분할 {a['fp']} 누락 {a['fn']} 검수 {a['review']}/{a['review_total']} 표시 없는 오류 {a['unflagged']}",
            )
    for a in d["original"]["after"]["detail"]:
        print("묶음", a["packet"], a["proposed"], "과분할", a["extra"], "누락", a["missed"])
    print("53.1 대비 조건", d["original"]["checks"])
    print("54 대비 조건", d["original"]["checks_vs54"])
    print("검산 일치 · 자동 등록 없음")


if __name__ == "__main__":
    main()
