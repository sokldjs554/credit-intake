"""Separate lock for the second evaluation after observing A."""

import json, hashlib
from pathlib import Path
from audit62 import validate, spec as previous, dev

R = Path(__file__).resolve().parent / "records/62b"


def spec():
    b = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(b).hexdigest()
        != "b88a78a2c66c02ba60aae48be584276a24eab573431c6555ef87c560f368f1a1"
    ):
        raise ValueError("wrong B plan")
    s = json.loads(b)
    validate(s)
    return s


def jobs():
    for v in ("original", "repeat", "reordered", "jpeg"):
        s = spec()
        for i, g in enumerate(s["packets"], 1):
            yield v, s, i, (g[1:] + g[:1] if v == "reordered" else g)
