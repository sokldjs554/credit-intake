"""Score a frozen, paired boundary benchmark using only the standard library."""

import hashlib, json
from pathlib import Path

R = Path(__file__).resolve().parent / "records/59"


def spec():
    b = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(b).hexdigest()
        != "ceeeef57d4fc5a88b4ba780b55b5443fa1cfa78bd714561aa785223c2c00a9ca"
    ):
        raise ValueError("reference changed")
    return json.loads(b)


def validate(s):
    seen = {}
    if list(s["docs"]) != [k for g in s["packets"] for k in g]:
        raise ValueError("document order")
    for k, d in s["docs"].items():
        if (
            d["pages"] != len(d["pixels"])
            or d["pages"] != d["last"] - d["first"] + 1
            or not d["max_prior"] < 0.94
        ):
            raise ValueError(k)
        for i, pixel in enumerate(d["pixels"], 1):
            if pixel in seen:
                old, j = seen[pixel]
                if k != old or not any(
                    i >= int(a) and i - int(a) == j - b and b <= j < int(a)
                    for a, b in d.get("copy", {}).items()
                ):
                    raise ValueError("duplicate outside paired copy")
            else:
                seen[pixel] = k, i
    return len(seen)
