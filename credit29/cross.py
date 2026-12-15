"""Retrain the selected configuration once per origin. Validation stays in origin."""

import argparse
import json
import subprocess
import sys
from pathlib import Path


def run(root, cache, reports):
    name = json.loads((reports / "selection.json").read_text())["pair"][0]
    cfg = json.loads((reports / (name + ".jsonl")).read_text().splitlines()[0])[
        "config"
    ]
    options = []
    for key in ("arch", "epochs", "mode", "lr", "seed", "threads", "device"):
        options.extend(["--" + key, str(cfg[key])])
    options.extend("--" + key for key in ("augment", "scratch") if cfg[key])
    for source in "ab":
        with (reports / ("cross" + source + ".jsonl")).open("x") as f:
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "credit29.train",
                    root,
                    cache,
                    "cross" + source,
                    "--source",
                    source,
                    *options,
                ],
                stdout=f,
                check=True,
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("root", "cache", "reports"):
        p.add_argument(arg, type=Path)
    run(**vars(p.parse_args()))
