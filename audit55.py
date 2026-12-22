from audit54 import R as PREV, rows, score, hashlib, json, spec as previous

R = PREV.parent / "55"


def spec():
    raw = (R / "plan.json").read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "188401dc08d1635ab4e0f9c93c22c02df4bba5d2f01183ac3b211439dc071d97"
    ):
        raise ValueError("55 manifest changed")
    return json.loads(raw)
