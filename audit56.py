from pathlib import Path
import hashlib, json
from audit54 import score, rows, spec as devspec

R = Path(__file__).resolve().parent / "records/56"


def spec():
    raw = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "e3ca6f7a74a281b139e387f60f45b36578bf88fa67d7278d8114738307cf2cef"
    ):
        raise ValueError("reference changed")
    return json.loads(raw)
