import pytest, json
from audit58 import R, rows, process, times, spec, challenge
from stage58.policy import signals, decide
from check58 import check


@pytest.mark.parametrize(
    "head", ["(뒤쪽) 안내", "【붙임2】(뒷면) 내역", "제2쪽", "(3쪽/4쪽)"]
)
def test_continuation(head):
    assert signals("앞면", head)["back"]


def edge(left, right, p=0.95, q=0.96, cut=0):
    return dict(
        before=[dict(split=cut, review=False)],
        signals=[signals(left, right)],
        tags=["none"],
        scores=[p],
        expanded=[q],
        evidence=[dict(text=True, appendix=False, consent=False)],
    )


def test_sequence_overrules_high_score():
    r = edge("신청서 (3-1)", "거래신청서 (3-2)", cut=1)
    assert decide(r) == [dict(split=0, review=True, reason="continuation")]


def test_restart_and_conflict():
    assert (
        decide(edge("대출 신청서 (2-2)", "별지 제7호 동의서 (2-1)", 0.01, 0.04))[0][
            "split"
        ]
        == 1
    )
    assert not decide(edge("신청서", "고객용 신청서"))[0]["split"]
    assert not decide(edge("신청서", "별지 제3호 확인서", 0.1, 0.1))[0]["split"]
    r = edge("신청서", "계약서")
    r["evidence"][0]["text"] = False
    assert not decide(r)[0]["split"]


def test_invalid_score():
    with pytest.raises(ValueError):
        decide(edge("가", "나", q=float("nan")))
    with pytest.raises(ValueError):
        times([2, 0])
    with pytest.raises(ValueError):
        times([float("inf")])


def test_fixed_scopes():
    s = spec()
    ch = challenge()
    assert len(s["docs"]) == 38 and sum(d["pages"] for d in s["docs"].values()) == 84
    assert len(ch["docs"]) == 46 and sum(d["pages"] for d in ch["docs"].values()) == 96
    assert len({h for d in ch["docs"].values() for h in d["pixels"]}) == 96
    assert [g[1] for g in ch["packets"][:9]] == ch["focus"][:9]


def test_complete_offline_audit():
    x = check()
    a = x["groups"]["original_all"]
    assert [a[m]["exact_docs"] for m in ["prior", "fast", "no_expansion", "after"]] == [
        10,
        10,
        21,
        23,
    ]
    assert a["after"]["multi_exact"] == 6 and a["after"]["unmarked"] == 4
    assert a["after"]["cut_terms"] == a["after"]["cut_copy"] == 0
    assert x["speed_ms"]["wins"] == 21
    assert x["additional"]["new_prior"] == x["additional"]["new_after"] == 4


@pytest.mark.parametrize("problem", ["repeat", "timing", "miss", "score"])
def test_corruption_rejected(tmp_path, problem):
    rr = rows(R / "results.jsonl")
    t = rows(R / "timing.jsonl")
    if problem == "repeat":
        rr[11]["prior"][0]["split"] ^= 1
    if problem == "timing":
        t[1]["after"] = -1
    if problem == "miss":
        rr.pop()
    if problem == "score":
        rr[0]["after"][0]["split"] ^= 1
    for name, data in [
        ("results", rr),
        ("timing", t),
        ("challenge", rows(R / "challenge.jsonl")),
    ]:
        (tmp_path / (name + ".jsonl")).write_text(
            "".join(json.dumps(r) + "\n" for r in data)
        )
    with pytest.raises(ValueError):
        process(tmp_path)


def test_selective_header(monkeypatch):
    from stage58 import pipeline

    with pipeline.fitz.open() as f:
        for i in range(2):
            f.new_page()
        pdf = f.tobytes()
    monkeypatch.setattr(pipeline, "ocr", lambda _: "read")
    assert pipeline.read_missing(pdf, ["가" * 12, "가" * 11]) == {1: "read"}
