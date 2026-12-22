from pathlib import Path
import json
from types import SimpleNamespace

import numpy as np
import pytest
import torch
from PIL import Image, ImageDraw
from audit51 import reference, boundaries, score, paired_interval
from stage51.data import plan, verify_disjoint, signature
from stage51.pair import pairs, features, PairHead, cosine
from stage51 import run
from stage51.review import review
from tools.demo_split import make_pdf


def image(i):
    im = Image.new("RGB", (336, 470), "white")
    ImageDraw.Draw(im).rectangle((42, 10 + i, 301, 30 + i), fill="black")
    return im


def test_disjoint():
    spec = plan()
    keys = sum(spec["packets"], [])
    assert len(keys) == len(set(keys)) == 36
    assert len({h for r in spec["docs"].values() for h in r["pixels"]}) == 81
    assert max(r["prior_max"] for r in spec["docs"].values()) < 0.94
    assert sum("신청" in r["title"] for r in spec["docs"].values()) == 25
    with pytest.raises(ValueError):
        verify_disjoint([image(2)], np.stack([signature(image(2))]))


def test_negatives_are_real_neighbours():
    (l, r), y = pairs(np.array([2, 1, 3]))
    assert list(zip(l[y == 0], r[y == 0])) == [(0, 1), (3, 4), (4, 5)]
    assert set(zip(l[y == 1], r[y == 1])) == {(1, 2), (1, 3), (2, 0), (2, 3), (5, 0), (5, 2)}


def test_head_is_reproducible():
    ims = [image(j) for j in [0, 12, 0, 0, 12, 22]]
    f = features(None, ims, np.ones((6, 1024), dtype="float32"))
    model = PairHead(f, [2, 1, 3], 15)
    a = model.predict(f)
    assert len(a) == 5 and all(0 <= x <= 1 for x in a)
    assert a == pytest.approx(PairHead(f, [2, 1, 3], 15).predict(f))
    assert np.isfinite(cosine(np.zeros((1, 3)), np.zeros((1, 3)))).all()
    assert model.predict(tuple(x[:1] for x in f)) == []


@pytest.mark.parametrize("n", [2, 3, 7])
def test_legacy_pairing(monkeypatch, n):
    ims = [image(i * 5) for i in range(n)]
    index = SimpleNamespace(score=lambda images: [0.0] * len(images))
    seen = []

    def choose(score, title, left, right):
        seen.append((left, right))
        return 0, "visual"

    monkeypatch.setattr(run, "choose", choose)
    monkeypatch.setattr(
        run, "predict", lambda i, h, p: ({"pair107": [0] * (n - 1)}, {"pair107": [0.1] * (n - 1)})
    )
    monkeypatch.setattr(run, "previous_page", lambda im: (None, im.tobytes()))
    row = run.compare(ims, index, {}, {})
    assert len(seen) == n - 1
    assert all(a[1] == b[0] for a, b in zip(seen, seen[1:]))
    assert row["review"] == [] and not row["registration"]


def test_page_errors_count_both_sides():
    spec = plan()
    truth, apps, n = reference(spec, 1, "original")
    assert n == 7 and len(apps) == 2
    d = dict(
        packet=1,
        variant="original",
        votes={"combined": [0, 0, 0, 0, 0, 1]},
        review=[],
        registration=False,
    )
    r = score(d, spec, "combined")
    assert (r["tp"], r["fp"], r["fn"], r["ranges"], r["matched"]) == (1, 0, 1, 1, 1)
    assert paired_interval([r], [r]) == [0, 0]
    assert boundaries([]) == {(1, 1)}


def test_review_always_manual():
    assert review(None, None, make_pdf([image(3)]))["registration"] is False
    with pytest.raises(ValueError):
        review(None, None, b"bad")


def test_evidence_recount():
    from audit51 import ROOT, recount

    r = recount(ROOT / "results.jsonl")
    assert r["repeat_exact"] == 12
    assert r["original"]["combined"]["matched"] == 10
    assert r["original"]["pair107"]["matched"] == 15
    assert r["original"]["pair107"]["multi_matched"] == 3
    assert r["original"]["pair71"]["matched"] == 17
    assert r["met"]
