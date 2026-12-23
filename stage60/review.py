"""Build a page-pair worklist from saved proposals. No reference labels required."""

import argparse, csv, sys, json
from pathlib import Path


def worklist(rows, variant, level=3):
    if level not in (2, 3, 4, 5):
        raise ValueError("level")
    seen = set()
    items = []
    for r in rows:
        if r["variant"] != variant:
            continue
        i = r["packet"]
        if i in seen:
            raise ValueError("repeated packet")
        seen.add(i)
        for j, b in enumerate(r["after"], 2):
            if b["level"] >= level:
                items.append((b["level"], i, j - 1, j, b["split"], b["reason"]))
    if not seen:
        raise ValueError("unknown variant")
    return sorted(items, key=lambda row: (-row[0], row[1], row[2]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--level", type=int, choices=(2, 3, 4, 5), default=3)
    p.add_argument("--variant", default="original")
    p.add_argument("--input", type=Path, default=Path("records/60/predictions.jsonl"))
    args = p.parse_args()
    with args.input.open(encoding="utf-8") as f:
        items = worklist(map(json.loads, f), args.variant, args.level)
    w = csv.writer(sys.stdout, lineterminator="\n")
    w.writerow(["level", "packet", "left", "right", "split", "reason"])
    w.writerows(items)
