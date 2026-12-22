import pytest
from stage53.context import predict


def run(*texts, p=0.8):
    n = len(texts)
    return predict(
        [(t, "") for t in texts],
        {"pair107": [p] * (n - 1), "pair143": [p] * (n - 1)},
        [[0] * n for _ in texts],
    )


def test_copy():
    t = "저축 계좌개설 신청서 " + ("설명 상세 기재사항 " * 20)
    assert not run(t + "은행보관용", t + "고객보관용")[0]["split"]
    assert run("예금신청서 은행용", "해외송금 신청서 고객용")[0]["split"]


def test_terms():
    assert run("예금신청서", "예금약관 [2025.1 개정, 2025.2 시행]")[0]["split"]
    assert not run("외환약정서", "제1조 적용범위 이 약정서는")[0]["split"]
    assert not run("기부신청서", "기부이용약관 제1조")[0]["split"]


def test_print():
    assert not run("신청서 2-254-2312", "상세 신청서 2-254-2312")[0]["split"]
    assert not run("보고서 (3-1)", "계약서 (3-2)")[0]["split"]


def test_missing():
    assert run("") == []
    with pytest.raises(ValueError):
        run("A", "B", p=float("nan"))


def test_agreement_article():
    assert run("약정서", "제1조 적용범위 이 약정서는")[0]["reason"] == "article_text"
    assert run("약정서", "자동차금융약관(보고일자:2021.01.10)", p=0.22)[0]["split"]
    assert not run("신규신청서", "신청서 2-031-2345", "동의서 2-031-2345")[1]["split"]


def test_link_is_not_only_no_cut():
    from audit53 import evaluate

    d = dict(pages=4, copy={"4": 1}, kind="application")
    counts, _ = evaluate([d], [dict(review=False, split=v) for v in [1, 0, 0]])
    assert counts["cut_copy"] == 0 and counts["linked"] == 0 and not counts["multi_exact"]


def test_both_ends():
    from audit53 import evaluate

    d = [
        dict(pages=1, kind="other"),
        dict(pages=2, kind="application", terms=[2]),
        dict(pages=1, kind="terms"),
    ]

    def f(vs):
        return evaluate(d, [dict(split=v, review=False) for v in vs])[0]

    assert f([1, 0, 1])["multi_exact"] == 1
    assert f([0, 0, 1])["multi_exact"] == 0
    assert f([1, 0, 0])["merged_terms"] == 1
    assert f([1, 1, 1])["cut_terms"] == 1
    with pytest.raises(ValueError):
        f([1, 1])
    with pytest.raises(ValueError):
        f([1, 2, 1])


def test_local(tmp_path):
    from stage53.local import labels, aggregate, offline
    import json

    with pytest.raises(PermissionError):
        offline("socket.connect", ())
    truth = tmp_path / "labels.json"
    d = dict(kind="application", pages=2, copy={"2": 1}, terms=[])
    truth.write_text(json.dumps([[d]]))
    docs = labels(truth)
    (tmp_path / "001.pdf").write_bytes(b"fake")

    def infer(pdf):
        return dict(before=[dict(split=1, review=True)], after=[dict(split=0, review=True)])

    r = aggregate(tmp_path, docs, infer)
    assert r["after"]["linked"] == 1 and not r["registration"] and "fake" not in json.dumps(r)
    (tmp_path / "002.pdf").write_bytes(b"fake")
    with pytest.raises(ValueError):
        aggregate(tmp_path, docs + docs, infer)
    for change in [dict(name="private"), dict(pages=21), dict(copy={"1": 2}), dict(terms=[0])]:
        truth.write_text(json.dumps([[dict(d, **change)]]))
        with pytest.raises(ValueError):
            labels(truth)


def test_nested_number_reset(monkeypatch):
    from stage53 import revised

    t = [("신청서", ""), ("신청서", "")]
    monkeypatch.setattr(
        revised, "predict", lambda *args: [dict(reason="form_start", split=1, review=False)]
    )
    old = [dict(reason="repeated_title", split=0, review=True)]
    result = revised.refine(t, {}, [], old)
    assert result == [dict(split=0, review=True, reason="internal_number_reset")]
    assert revised.refine(t, {}, [], [dict(reason="visual107")])[0]["split"] == 1


def test_frozen_comparison():
    from check53 import report, export, R, json

    data = report()
    assert data == json.loads((R / "summary.json").read_bytes())
    assert data["original"]["checks"]["more_multi"] is False
    assert data["hold_original"]["after"]["detail"][3]["proposed"] == [[1, 13], [14, 17]]
    assert data["hold_reordered"]["after"]["multi_exact"] == 1
    assert data["local_counts_match"]
    assert (R / "boundaries.csv").read_bytes() == export()
