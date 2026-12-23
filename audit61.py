"""Paired comparison. No external packages required."""

import json, hashlib
from pathlib import Path
from audit60 import spec as dev
from audit59 import validate

R = Path(__file__).resolve().parent / "records/61"


def spec():
    b = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(b).hexdigest()
        != "bbbb0b3fec21a1f15f520fd6e7ba280254303da981c4dffb6379922a95c9229a"
    ):
        raise ValueError("reference changed")
    s = json.loads(b)
    validate(s)
    return s


def jobs():
    for variant in (
        "dev",
        "original",
        "repeat",
        "reordered",
        "jpeg",
        "dev_jpeg",
        "jpeg_repeat",
    ):
        s = dev() if variant.startswith("dev") else spec()
        for i, g in enumerate(s["packets"], 1):
            if variant in ("jpeg_repeat", "dev_jpeg") and i > 3:
                continue
            yield variant, s, i, (g[1:] + g[:1] if variant == "reordered" else g)
