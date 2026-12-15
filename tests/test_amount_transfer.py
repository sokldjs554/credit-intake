import itertools
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pytest
import torch
from PIL import Image

from credit27.compare import collapse
from credit29.data import partition
from credit29.domestic import number, private_eval
from credit29.evaluate import result, summary
from credit29.reader import Reader, agreement, prefix_beam, sequence_score
from credit29.train import model, transform


def test_repeated_digit_and_blank_mass():
    p = torch.full((3, 11), -100.0)
    p[:, 0] = torch.tensor([-3.0, 2.0, -2.0])
    p[:, 1] = torch.tensor([2.0, -3.0, 3.0])
    probs = (p / 1.6).softmax(1).numpy()
    mass = Counter()
    for ids in itertools.product([0, 1], repeat=3):
        s = collapse(ids, [1] * 3)[0]
        mass[s] += np.prod([probs[i, j] for i, j in enumerate(ids)])
    assert prefix_beam(probs) == mass.most_common(1)[0][0] == "00"
    for s in ("0", "00"):
        assert sequence_score(p, s) == pytest.approx(mass[s])
    assert agreement(("00", 1, p), ("0", 1, p)) < 0
    assert agreement(("", 1, p), ("", 1, p)) < 0


@pytest.mark.parametrize("mode,arch", [("original", "base"), ("paper", "res")])
def test_blank_transform(mode, arch):
    arr = transform(np.full((32, 600), 255, np.uint8), mode)
    assert arr.shape == (32, 160) and np.isfinite(arr).all() and not arr.any()
    assert model(arch).eval()(torch.from_numpy(arr[None, None])).shape == (1, 40, 11)


def test_checkpoint_guard(tmp_path):
    with pytest.raises(ValueError, match="changed"):
        Reader("noise", tmp_path, tmp_path, {"sha256": "0" * 64})


def test_splits_and_calibration():
    assert {partition(str(i)) for i in range(1000)} == {"train", "dev", "cal", "lock"}
    path = Path("records/29")
    policy = json.loads((path / "selection.json").read_text())
    rows = json.loads((path / "cal.json").read_text())
    keep = [r for r in rows if r["score"] > policy["threshold"]]
    assert all(r["same"] and r["exact"] for r in keep)
    assert len(keep) == policy["retained"] == 142
    assert any(not r["exact"] and r["score"] == policy["threshold"] for r in rows)


@pytest.mark.parametrize(
    "bad", ["3,00", "2.00", "+1", "9*9", "20원", "012,345", "1 2", None]
)
def test_unsafe_numeric_format(bad):
    assert not number(bad)


def fixture(root, source):
    for sub in ("images", "labels"):
        (root / sub).mkdir()
    Image.new("L", (128, 32), 255).save(root / "images/P.png")
    meta = {"width": 128, "height": 32}
    if source == "632":
        obj = {
            "Dataset": {
                "images": {**meta, "writer_num": "privatewriter"},
                "annotations": [
                    {
                        "polygon": {
                            "type": 5,
                            "points": [0, 0, 128, 0, 0, 32, 128, 32],
                            "text": "9,653",
                        },
                        "bbox": {"x": 0, "y": 0, "width": 128, "height": 32},
                    }
                ],
            }
        }
        (root / "styles.json").write_text(json.dumps({"type_map": {"5": "hand"}}))
    else:
        obj = {
            "Dataset": {"identifier": "IMG_OCR_6_F"},
            "Images": {**meta, "identifier": "P"},
            "bbox": [
                {
                    "x": [0, 0, 128, 128],
                    "y": [0, 32, 0, 32],
                    "data": "9,653",
                    "data_type": 2,
                }
            ],
        }
    (root / "labels/p.png.json").write_text(json.dumps(obj))


def fake_reader(im, y):
    assert y == "9653" and im.shape == (32, 128)
    return {"review": result(y, "", 1.0), "test": result(y, "0653", 1.0)}


@pytest.mark.parametrize("source,style", [("632", "hand"), ("71301", "unspecified")])
def test_private_reader(tmp_path, source, style):
    fixture(tmp_path, source)
    res = private_eval(tmp_path, source, fake_reader)
    values = res["metrics"][style]
    assert values["review"]["cer"] == 1 and values["review"]["hold"] == 1
    assert values["test"]["cer"] == 0.25 and not res["eligible_for_registration"]
    assert all(x not in str(res) for x in ("9653", "0653", "privatewriter", "P.png"))
    if source == "71301":
        (tmp_path / "styles.json").write_text(
            json.dumps({"reviewed": {"p": {"0": "print"}}})
        )
        assert private_eval(tmp_path, source, fake_reader)["metrics"]["print"] == values
    Image.new("L", (128, 32)).save(tmp_path / "images/Q.png")
    with pytest.raises(ValueError):
        private_eval(tmp_path, source, fake_reader)


def test_print_recount():
    folder = Path("records/30")
    rows = [
        json.loads(s) for s in (folder / "printed-rows.jsonl").read_text().splitlines()
    ]
    for k, total in json.loads((folder / "printed.json").read_text()).items():
        assert summary(rows, k) == total


def test_paired_historical_counts_and_reports():
    from credit29.recount import run

    actual = json.loads(json.dumps(run()))
    assert actual == json.loads(Path("records/29/recount.json").read_text())
    assert set(actual["prior_decision_and_edit_matches"].values()) == {6710}
    assert actual["lock"]["review"]["review"]["wrong"] > 0
