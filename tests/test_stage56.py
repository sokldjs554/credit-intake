import pytest
import numpy as np
import torch
from PIL import Image
from stage56.model import describe, features, fit, probabilities
from stage56.decision import decide


def row(split=0, reason="visual107"):
    return dict(split=split, reason=reason, review=False, flags=[])


def test_no_silent_conflicting_score():
    a, b = decide([row(reason="client_counterpart"), row(), row(1)], [0.99, 0.99, 0.01])
    assert [r["split"] for r in a] == [1, 1, 0]
    assert [r["split"] for r in b] == [0, 1, 0]
    assert all("disagree" in r["flags"] and r["review"] for r in b)
    assert b[0]["reason"] == "protected"


def test_bad_and_uncertain_scores():
    for q in (np.nan, np.inf, -0.01, 1.01):
        with pytest.raises(ValueError):
            decide([row()], [q])
    with pytest.raises(ValueError):
        decide([], [0.5])
    assert decide([row()], [0.5])[1][0]["review"]


def test_rendered_features_and_learning():
    torch.set_num_threads(1)
    im = Image.new("L", (86, 121), 255)
    pages = [describe(im, t) for t in ("", "신용거래 신청서 1/2", "신용거래 신청서 2/2")]
    x = np.stack([features(pages[0], pages[1]), features(pages[1], pages[2])])
    assert x.shape == (2, 91) and np.isfinite(x).all()
    models = []
    for _ in range(2):
        m, trace = fit(x, [1, 0], [0.5, 0.5], 56)
        assert trace[-1][-1] < trace[0][-1]
        models.append(probabilities([m], pages))
    assert models[0] == models[1] and models[0][0] > 0.5 > models[0][1]
    assert probabilities([m], pages[:1]) == []
    with pytest.raises(ValueError):
        probabilities([m], [])


def test_cross_group_exclusion():
    from audit56 import cross, R, rows

    records = rows(R / "cross.jsonl")
    data = cross(records)
    assert sum(c["docs"] for c in data.values()) == 171
    records[0]["documents"][0]["host"] = records[1]["documents"][0]["host"]
    with pytest.raises(ValueError):
        cross(records)


def test_replay_complete(tmp_path):
    from audit56 import R, report, export, json

    d = report()
    assert d == json.loads((R / "summary.json").read_bytes())
    assert export() == (R / "boundaries.csv").read_bytes()
    assert d["original"]["after"]["pages"] == 95 and d["original"]["after"]["multi"] == 3
    (tmp_path / "test.jsonl").write_bytes((R / "test.jsonl").read_bytes())
    (tmp_path / "repeat.jsonl").write_bytes(b"")
    with pytest.raises(ValueError):
        report(tmp_path)
