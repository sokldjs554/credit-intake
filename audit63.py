"""Offline paired audit, no OCR engine or third-party packages."""
import sys
import json
import hashlib
import math
from collections import Counter, defaultdict
from pathlib import Path

from audit59 import validate
from audit60 import rows, measure, table, times
from audit62 import verify
from audit62b import spec as old_spec, R as prior_dir
from stage62.refine import refine
from stage63.policy import decide
from stage63.infer import queue

R = Path(__file__).resolve().parent / "records/63"


def spec():
    b = (R / "plan.json").read_bytes()
    if hashlib.sha256(b).hexdigest() != "7a141f12c78bae835dda3bfc109779057de48dcf6c8ad517965e4b61ea6bcc08":
        raise ValueError("plan changed")
    s = json.loads(b)
    validate(s)
    return s


def jobs():
    for v in ["dev", "dev_jpeg", "test", "test_repeat", "test_reordered", "test_jpeg"]:
        s = old_spec() if v.startswith("dev") else spec()
        for i, g in enumerate(s["packets"], 1):
            yield v, s, i, g[1:]+g[:1] if v == "test_reordered" else g


def review_list(records, variant):
    pending = []
    seen = set()
    for r in records:
        if r["variant"] != variant:
            continue
        i = r["packet"]
        if i in seen:
            raise ValueError("duplicate packet")
        seen.add(i)
        pending.extend(dict(packet=i, **x) for x in queue(r) if x["review"])
    if not seen:
        raise ValueError("unknown variant")
    return sorted(pending, key=lambda x: (-x["changed"], x["packet"], x["right"]))
