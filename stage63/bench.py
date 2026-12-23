"""Run each implementation separately, exchanging order on the second pass."""
from pathlib import Path
import json
import sys
from .infer import setup, infer
from stage62.second import infer as legacy
from stage53.marks import degraded
from stage59.data import packet


def paired(pdf, models, first):
    results = {}
    for name, fn in ([("old", legacy), ("new", infer)] if first else
                     [("new", infer), ("old", legacy)]):
        results[name] = fn(pdf, *models)
    (old, t), (new, u) = results["old"], results["new"]
    if old != {k: v for k, v in new.items() if k not in ("signals", "proposed")}:
        raise ValueError("reusing the text layer changed the baseline")
    return new, dict(legacy_first=first, **t, **u)


def run(models, tasks, folders, out):
    out.mkdir(parents=True, exist_ok=True)
    with (out/"predictions.jsonl").open("x") as p, (out/"timing.jsonl").open("x") as t:
        for v, s, i, g in tasks:
            pdf = packet(s, g, folders[v.split("_")[0]])
            if "jpeg" in v:
                pdf = degraded(pdf, 6000+i)[0]
            row, clock = paired(pdf, models, (i + int("repeat" in v)) % 2 == 1)
            for f, data in ((p, row), (t, clock)):
                print(json.dumps(dict(variant=v, packet=i, **data)), file=f, flush=True)
            print(v, i, flush=True)


if __name__ == "__main__":
    from audit63 import jobs
    root, out = map(Path, sys.argv[1:])
    run(setup(root), jobs(), {"dev":root/"62b", "test":root/"63"}, out)
