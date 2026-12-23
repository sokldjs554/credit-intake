"""Build a label-free review queue. A changed proposal never commits a boundary."""

import csv, json, sys, argparse
from pathlib import Path


def review_pairs(result):
    for right, (old, a, b) in enumerate(
        zip(result["before"], result["after"], result["final"], strict=True), 2
    ):
        conflict = old["split"] != b["split"]
        flag = conflict or b["review"]
        yield dict(
            left=right - 1,
            right=right,
            baseline=old["split"],
            proposed=b["split"],
            conflict=int(conflict),
            level=b["level"],
            reason=b["reason"],
            needs_review=int(flag),
            decision=None if flag else b["split"],
        )


def pending(records, variant):
    queue = []
    seen = set()
    for r in records:
        if r["variant"] != variant:
            continue
        i = r["packet"]
        if i in seen:
            raise ValueError("duplicate packet")
        seen.add(i)
        queue.extend(
            dict(packet=i, **pair) for pair in review_pairs(r) if pair["needs_review"]
        )
    if not seen:
        raise ValueError("no such variant")
    return sorted(
        queue, key=lambda x: (-x["conflict"], -x["level"], x["packet"], x["right"])
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--variant", default="original")
    p.add_argument("--input", type=Path, default=Path("records/62b/predictions.jsonl"))
    args = p.parse_args()
    with args.input.open(encoding="utf8") as f:
        data = pending(map(json.loads, f), args.variant)
    if data:
        w = csv.DictWriter(sys.stdout, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)
