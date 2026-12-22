"""Replay cross-document image screening. Never count internal copies as new forms."""

from pathlib import Path
import sys
import numpy as np
from .run import training, first, PLAN, json, verified, corpus
from .followup import hold


def check(s, cache, history):
    for g in s["packets"]:
        _, x = verified(s, g, cache)
        offset = 0
        for key in g:
            doc = s["docs"][key]
            end = offset + doc["pages"]
            score = float((x[offset:end] @ history.T).max())
            if score >= 0.94 or abs(score - doc.get("max_prior", score)) > 1e-5:
                raise ValueError("cross-source similarity or reference drift: " + key)
            history = np.vstack([history, x[offset:end]])
            offset = end
    return history


def run(c22, c25, weights, past, old, new):
    _, _, _, history, _ = training(c22, c25, weights, past)
    old.mkdir(exist_ok=True, parents=True)
    new.mkdir(exist_ok=True, parents=True)
    for d in [first(), json.loads(PLAN.with_name("second.json").read_bytes())]:
        history = np.vstack([history] + [verified(d, g, old)[1] for g in d["packets"]])
    for expected, s in ((573, corpus()), (740, hold())):
        if len(history) != expected:
            raise ValueError("history")
        history = check(s, new, history)
        print(expected, "prior pages,", len(history) - expected, "checked", flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
