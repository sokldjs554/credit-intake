"""Pure Python re-scoring of saved proposals; not an inference entry point."""

import json, hashlib
from pathlib import Path
from audit53 import rows, summarize, R as PREV, spec as dev1

R = PREV.parent / "54"


def spec():
    raw = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "74148bc191c299f7e49003d3eafcee720ec033281fe4074c4132ff34635e01f6"
    ):
        raise ValueError("manifest changed")
    return json.loads(raw)
