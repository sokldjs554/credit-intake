"""Post-evaluation diagnostics. Never changes weights or thresholds."""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from credit29.data import load
from credit29.reader import frozen, sequence_score


def audit(root, cache, out):
    policy, nets = frozen(
        cache,
        out,
        ["clean", "noise", *json.loads((out / "freeze.json").read_text())["pair"]],
    )
    groups = {}
    for part in ["train", "dev", "cal", "lock"]:
        groups[part] = {y for _, _, _, y in load(root, cache, part)}
    if sum(map(len, groups.values())) != len(set.union(*groups.values())):
        raise ValueError("overlapping amount groups")
    test = load(root, cache, "test")
    case = {}
    main = policy["pair"][0]
    examples = [
        json.loads(s) for s in (out / "test-rows.jsonl").read_text().splitlines()
    ]
    by_contrast = {}
    for row, (bank, i, im, y) in zip(examples, test, strict=True):
        if (bank, i) != (row["source"], row["index"]):
            raise ValueError("row mismatch")
        contrast = np.ptp(np.percentile(im, [2, 95]))
        bucket = (
            "under80" if contrast < 80 else "80to159" if contrast < 160 else "160plus"
        )
        stats = by_contrast.setdefault(bucket, Counter())
        stats["n"] += 1
        for k in ["noise", main, "review"]:
            stats[k + "_" + row[k][0]] += 1
        if bank == "a" and i == 1935:
            for name, net in nets.items():
                text, conf, logits, _ = net.read(im)
                case[name] = {
                    "correct_greedy": text == y,
                    "min_emission": conf,
                    "sequence_score": sequence_score(logits, text),
                }
    return {
        "distinct_amounts": {k: len(g) for k, g in groups.items()},
        "amount_overlap_between_partitions": 0,
        "official_test_amount_in_train_rows": sum(
            y in groups["train"] for _, _, _, y in test
        ),
        "official_test_by_contrast": by_contrast,
        "A1935": case,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("root", "cache", "out"):
        p.add_argument(arg, type=Path)
    print(json.dumps(audit(**vars(p.parse_args())), indent=2))
