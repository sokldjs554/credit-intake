"""Rescore frozen outputs without models or network access."""

import hashlib, json
from pathlib import Path

R = Path(__file__).resolve().parent / "records/58"


def spec():
    b = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(b).hexdigest()
        != "07bc9b12f82544e45cf159e4b2aedbb30df8cb492eb86222a5835db7fb4ca857"
    ):
        raise ValueError("reference changed")
    return json.loads(b)
