"""Recalculate all counts with the standard library."""

from pathlib import Path
import json, hashlib

R = Path(__file__).resolve().parent / "records/57"


def spec():
    raw = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "9138fdcb9da94cf39a712aab32fa75f29f903218ad0bec8c76cd43133069cac1"
    ):
        raise ValueError("manifest changed")
    return json.loads(raw)
