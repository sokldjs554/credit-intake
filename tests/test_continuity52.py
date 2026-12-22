import pytest
from stage52.continuity import describe, segment


def run(*titles, p=0.96):
    return [r["split"] for r in segment([describe(t, "") for t in titles], [p] * (len(titles) - 1))]


def test_bundle():
    assert run(
        "은행용 지급보증거래 신청서",
        "[은행용] 지급보증거래 이용약관",
        "고객용 지급보증거래 신청서",
        "[고객용] 지급보증거래 이용약관",
        "외환 신청서",
    ) == [0, 0, 0, 1]


def test_copies():
    assert run(
        "카드재발급신청서(당사용)", "카드재발급신청서(고객교부용)", "해지신청서(고객용)"
    ) == [0, 1]
    assert run("자동차신청서", "자동차신청서", p=0.03) == [1]
    assert run("당사용 대출신청서", "고객용 대출신청서", "당사용 대출신청서") == [0, 1]
    assert run("당사용 대출신청서", "해지신청서", "고객용 대출신청서") == [1, 1]


def test_terms():
    assert run("환전신청서", "환전이용약관", "국외송금약관", "제3조 환급") == [0, 1, 0]
    assert run("환전신청서", "기기임대약관") == [1]
    assert run("추가약정서", "추가약정서", p=0.01) == [1]
    assert not describe("대출약정서 본인은 고객교부용을 수령합니다", "").copy


def test_series():
    assert run("청구신청서. 1/4", "청구신청서 2/4", "별도 내용", "기재란", "계약신청서 1/2") == [
        0,
        0,
        0,
        1,
    ]
    assert run("계약신청서 #XYZ-132", "유의사항 #XYZ-132", "동의서 #XYZ-133", p=0.02) == [0, 1]


def test_ocr():
    assert run("", "", p=0.17) == [0]
    assert describe("", "고객용 대출 신청서").copy
    assert not describe("신청서\n" + "가" * 55 + "고객용", "").copy


@pytest.mark.parametrize("scores", [[], [0.1, 0.3], [float("nan")], [-0.1], [1.1]])
def test_bad(scores):
    with pytest.raises(ValueError):
        segment([describe("", "")] * 2, scores)


def test_two_sided():
    from audit52 import score

    spec = dict(
        packets=[["a", "b", "c"]],
        docs={
            k: dict(
                title="신청서", kind="application", pages=n, roles={"2": "terms"} if n == 2 else {}
            )
            for k, n in zip("abc", [1, 2, 1])
        },
    )

    def metrics(v):
        return score(spec, dict(packet=1, shift=0, scores={"pair107": v}), "pair107")[0]

    assert metrics([1, 0, 1])["multi_exact"] == 1
    assert metrics([1, 1, 1])["terms_fp"] == 1
    for votes in ([0, 0, 1], [1, 0, 0], [1, 1, 1]):
        assert metrics(votes)["multi_exact"] == 0
    with pytest.raises(ValueError):
        metrics([1, 1])


def test_single_page_and_limits(monkeypatch):
    from stage52 import review

    monkeypatch.setattr(review, "infer", lambda *_: dict(scores={"pair107": []}, context=[]))
    result = review.review(None, None, b"%PDF-")
    assert result["proposed_ranges"] == [[1, 1]]
    assert result["registration"] is False
    with pytest.raises(ValueError):
        review.review(None, None, b"")


def test_gates():
    from stage52.guard import header, transition

    def do(a, b, p=0.9):
        return transition([header(a, "")], header(b, ""), p, p, 0.01)[0]

    assert not do("대출신청서", "대출거래약관")
    assert do("대출약정서", "대출거래약관", 0.1)
    assert not do("점포 신청서", "※ 본 신청서를 받은 경우", 0.6)
    assert not do("임대차 신청서", "개인정보 수집 동의서 1/2", 0.6)
    assert do("대출신청서", "송금신청서", 0.1)


def test_guard_conflict_and_invalid_length():
    from stage52.guard import guard
    import numpy as np

    pages = [("당사용 환전신청서", ""), ("고객용 환전신청서", "")]
    row = guard(pages, dict(pair107=[0.98], pair143=[0.71]), np.eye(2))[0]
    assert row == dict(split=0, review=True, reason="matched_copy")
    with pytest.raises(ValueError):
        guard(pages, dict(pair107=[], pair143=[]), np.eye(2))


def test_repeat_audit_rejects_mismatch():
    from audit_guard52 import check

    a = [dict(packet=1, shift=0, guarded=[], scores=dict(pair107=[]))]
    b = [
        dict(
            packet=1,
            registration=False,
            status="review",
            decisions=[],
            proposed_ranges=[[1, 1]],
            before=[[1, 1]],
            check_pages=[],
        )
    ]
    assert check(a, b, "guarded") == 1
    b[0]["registration"] = True
    with pytest.raises(ValueError):
        check(a, b, "guarded")


def test_archived_metrics(capsys):
    from check52 import main
    main()
    assert "별도 실행 일치" in capsys.readouterr().out
