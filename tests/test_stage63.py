from copy import deepcopy
from pathlib import Path
import json
import pytest

from audit63 import spec, check_clock, review_list, gate
from stage63.policy import features, decide
from stage63.infer import queue


def pair(left, right, split=1, scan=False):
    texts = [("", x) if scan else (x, "") for x in (left, right)]
    signals = features(texts, {})
    old = [dict(split=split, reason="retain", level=2, review=False)]
    before = deepcopy(old)
    result = decide(old, old, signals)
    assert before == old
    return result[0]


@pytest.mark.parametrize("reference", [
    "특정 근담보 채무자가 다음 약정서에 의한 거래",
    "원약정서상의 채무 표시",
    "■ 기 설정한 담보권의 표시",
    "양도 채권의 표시",
])
def test_contract_reference(reference):
    x = pair("채권 양도 계약서 계약 당사자", reference)
    assert (x["split"], x["review"], x["reason"]) == (0, True, "body_reference")


@pytest.mark.parametrize("scan", [True, False])
def test_running_heading(scan):
    left = "대출거래약정서 본 약정서 말미에 기재한 본인"
    assert pair(left, "대출거래약정서 이전 조항의 조건과 동일", scan=scan)["split"] == 0
    assert pair(left, "대출거래약정서 귀중 새 계약", scan=scan)["split"] == 1
    assert pair(left, "2. 대출 실행 방법: 채무자의 요청", scan=scan)["split"] == 0


@pytest.mark.parametrize("title", [
    "개인(신용)정보 수집·이용 필수 동의서 수신자 귀하",
    "개인(신용)정보 제3자 제공 필수 동의서 수신자 귀하",
    "기업신용정보 제공 동의서 기관 제출용",
])
def test_separate_credit(title):
    x = pair("기존 공통 동의서의 내용", title, split=0)
    assert x["split"] == 1 and x["review"]


def test_claim_attachment():
    x = pair("보험금 청구서", "보험금 청구를 위한 개인신용정보 수집 동의서 귀하", 0)
    assert x["split"] == 0


@pytest.mark.parametrize("damaged", [
    "개인(신용)정보 수집·이용 필수 XX 귀하",
    "대한민국정부 인지세 자서확인 대출",
])
@pytest.mark.parametrize("prior", [0,1])
def test_unclear_is_review_only(damaged, prior):
    y = pair("앞 서류", damaged, prior, True)
    assert y["split"] == prior and y["review"]


def test_mismatch_length():
    with pytest.raises(ValueError):
        decide([], [{}], [])


def test_plan_independent():
    s = spec()
    assert len(set(d["issuer"] for d in s["docs"].values() if d["track"]=="new")) == 9
    assert len([d for d in s["docs"].values() if d["track"]=="new"]) == 29


def test_conflict_not_final():
    r = dict(before=[dict(split=1)], final=[dict(split=0)],
             proposed=[dict(split=1,review=False,reason="test")])
    assert list(queue(r))[0]["decision"] is None
    r.update(packet=1,variant="test")
    with pytest.raises(ValueError):
        review_list([r,r],"test")


def test_timer_corruption():
    t = dict(legacy_first=True, shared_ms=2, post_ms=1, total_ms=3, before_ms=2,
             extra_ms=1, after_ms=3, added_ms=1, final_ms=4)
    check_clock(t, True)
    for broken in (dict(total_ms=4),dict(added_ms=-1),dict(post_ms=float("nan")),
                   dict(legacy_first=False)):
        with pytest.raises(ValueError):
            check_clock(dict(t,**broken), True)


def test_gate_considers_both_baselines():
    x = dict(exact_docs=5, fn=1, fp=1, silent=0, silent_fp=0)
    assert gate(dict(v61=x, v62b=x, v63=x))
    for change in (dict(exact_docs=4), dict(fn=2), dict(fp=2),
                   dict(silent=1), dict(silent_fp=1)):
        assert not gate(dict(v61=x, v62b=x, v63=dict(x,**change)))


def test_regression_and_artifacts():
    from check63 import check
    summary = check()
    v = summary["groups"]["dev"]["v63"]
    assert (v["fp"], v["fn"], v["exact_docs"]) == (0,0,19)
    j = summary["groups"]["dev_jpeg"]["v63"]
    assert (j["silent"], j["fn"]) == (0,2)
    assert not summary["automatic_registration"]
