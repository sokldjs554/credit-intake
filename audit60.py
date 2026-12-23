"""Recalculate stage 60 from paired records, offline."""

import hashlib, json
from pathlib import Path

R = Path(__file__).resolve().parent / "records/60"


def spec():
    b = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(b).hexdigest()
        != "ea64b69e8025a352514c1012e4207c26e13541ab95a14553fcf5d12fe84d6f71"
    ):
        raise ValueError("reference changed")
    return json.loads(b)
