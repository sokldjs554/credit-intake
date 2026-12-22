"""Audit a separate follow-up. 57 test documents are now development data."""

from audit57 import R, rows, hashlib, json, check_row, score, sys, Path, median
from stage57.veto import revise


def spec():
    b = (R / "follow.json").read_bytes()
    if (
        hashlib.sha256(b).hexdigest()
        != "9eff934f18ebc2cd3878be1a3e48b88a5fdbd96cff8bcd186c9c65e504c053ab"
    ):
        raise ValueError("follow-up changed")
    return json.loads(b)
