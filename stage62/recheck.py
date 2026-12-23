"""Apply a text-only post-pass to already inferred 61 and 62A packets."""

from pathlib import Path
import json, sys
from audit62 import R, rows, jobs
from stage58.data import assemble
from .second import apply

if __name__ == "__main__":
    old, new, out = map(Path, sys.argv[1:])
    out.mkdir(exist_ok=True, parents=True)
    with (out / "regression.jsonl").open("x") as f:
        for (v, s, i, g), r in zip(jobs(), rows(R / "predictions.jsonl"), strict=True):
            if v not in ("dev", "original", "reordered"):
                continue
            pdf = assemble(s, g, old if v == "dev" else new)
            x, y = apply(pdf, r)
            print(json.dumps(dict(packet=i, variant=v, roles=x, final=y)), file=f)
