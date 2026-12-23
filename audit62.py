"""Standard library replay and integrity checks."""

from pathlib import Path
import json, hashlib
from audit59 import validate
from audit61 import spec as dev

R = Path(__file__).resolve().parent / "records/62"


def spec():
    b = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(b).hexdigest()
        != "8819bc20365c2f2b58cad3579c772429fd561efb943f5e881d74d459f6422f85"
    ):
        raise ValueError("reference changed")
    d = json.loads(b)
    validate(d)
    return d


def jobs():
    for variant in ["dev", "original", "repeat", "reordered", "jpeg", "dev_jpeg"]:
        s = dev() if variant.startswith("dev") else spec()
        for i, g in enumerate(s["packets"], 1):
            yield variant, s, i, (g[1:] + g[:1] if variant == "reordered" else g)
