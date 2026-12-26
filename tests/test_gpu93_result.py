import json

import pytest

from stage95.verify_gpu93 import CPU, SUPPLEMENT, audit, validate


def test_gpu_replay_matches_record():
    saved = json.loads((SUPPLEMENT / "audit.json").read_text())
    actual = audit(SUPPLEMENT / "gpu93-result.json")
    assert json.loads(json.dumps(actual)) == saved
    assert actual["matched"] == 8
    assert actual["normalized_matches"] == 8
    assert actual["unknown"] == 8
    assert actual["before"] == actual["after"] == {"inside": 3, "outside": 1}
    assert actual["counterfactual_outside_histogram"] == {"1": 3**8}


@pytest.mark.parametrize("change", [
    {"pixels": "0"*64}, {"right": 3}, {"ms": float("nan")}, {"ms": 0},
    {"packet": 2}, {"answer": "START?"},
])
def test_malformed_row(change):
    run = json.loads((SUPPLEMENT / "gpu93-result.json").read_text())
    reference = {r["packet"]: r for r in map(json.loads, CPU.read_text().splitlines())}
    run["results"][0].update(change)
    with pytest.raises(ValueError):
        validate(run, reference)


def test_order_independence_and_partial_input():
    run = json.loads((SUPPLEMENT / "gpu93-result.json").read_text())
    reference = {r["packet"]: r for r in map(json.loads, CPU.read_text().splitlines())}
    run["results"].reverse()
    assert validate(run, reference).keys() == reference.keys()
    run["results"].pop()
    with pytest.raises(ValueError, match="missing result"):
        validate(run, reference)
