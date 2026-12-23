import json, sys
from pathlib import Path
from audit571 import spec, rows, R
from stage56.train import read_packet
from .pipeline import run as infer


def run(index, heads, models, cache, out):
    s = spec()
    with (out / "dev.jsonl").open("x") as f:
        for i, (g, old) in enumerate(
            zip(s["packets"], rows(R / "follow.jsonl")[:8], strict=True), 1
        ):
            b = read_packet(s, g, cache)[0]
            t = infer(b, index, heads, models)
            print(
                json.dumps(
                    dict(packet=i, variant="original", prior=old["updated"], **t)
                ),
                file=f,
                flush=True,
            )
            print("dev", i, flush=True)
