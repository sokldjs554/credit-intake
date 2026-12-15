"""Verify per-row evidence against published totals. No checkpoint or dataset required."""

import json
from collections import Counter
from pathlib import Path

from credit29.evaluate import summary


def read(path):
    return [json.loads(s) for s in path.read_text().splitlines()]


def recount(folder, split, size):
    rows = read(folder / (split + "-rows.jsonl"))
    totals = json.loads((folder / (split + ".json")).read_text())
    ids = ("doc", "page", "word") if split == "printed" else ("source", "index")
    if len({tuple(r[k] for k in ids) for r in rows}) != len(rows) or len(rows) != size:
        raise ValueError("missing or duplicate rows")
    for key, metrics in totals.items():
        if summary(rows, key) != metrics:
            raise ValueError("aggregate mismatch")
        for row in rows:
            status, edits, ms = row[key]
            if (
                status not in ("correct", "wrong", "hold")
                or (status == "correct") != (edits == 0)
                or ms < 0
                or (status == "hold" and edits != row["digits"])
            ):
                raise ValueError("invalid decision")
    return rows


def details(rows, main):
    paired = Counter(r["noise"][0] + "_" + r[main][0] for r in rows)
    risk = {}
    for key in ["old", "path95", "review"]:
        accepted = [r for r in rows if r[key][0] != "hold"]
        wrong = sum(r[key][0] == "wrong" for r in accepted)
        risk[key] = {
            "retained": len(accepted),
            "wrong": wrong,
            "coverage": len(accepted) / len(rows),
            "risk": wrong / len(accepted) if accepted else None,
        }
    for flag, key in [("legacy_agree", "noise"), ("agree", main)]:
        agree = [r for r in rows if r[flag]]
        risk[flag] = {
            "same": len(agree),
            "wrong": sum(r[key][0] == "wrong" for r in agree),
        }
    return {
        "noise_to_selected": paired,
        "review": risk,
        "error_distances": Counter(r[main][1] for r in rows if r[main][0] == "wrong"),
        "errors_by_length": {
            n: summary([r for r in rows if r["digits"] == n], main)
            for n in sorted({r["digits"] for r in rows})
        },
    }


def run():
    folder = Path("records/29")
    frozen = json.loads((folder / "freeze.json").read_text())
    main = frozen["pair"][0]
    held = recount(folder, "lock", 757)
    test = recount(folder, "test", 6710)
    prior = read(Path("records/27/models.jsonl"))
    if not all(
        (a["source"], a["index"], a["digits"]) == (b["bank"], b["row"], b["digits"])
        for a, b in zip(test, prior, strict=True)
    ):
        raise ValueError("unpaired historical data")
    agreement_counts = {
        k: sum(a[k][:2] == b[previous][:2] for a, b in zip(test, prior, strict=True))
        for k, previous in [("noise", "noise"), ("clean", "clean"), ("old", "review")]
    }
    ids = []
    for rows in [
        recount(folder, "dev", 491),
        json.loads((folder / "cal.json").read_text()),
        held,
    ]:
        ids.extend((r["source"], r["index"]) for r in rows)
    if len(ids) != len(set(ids)) or len(ids) != 1448:
        raise ValueError("partition issue")
    printed = recount(Path("records/30"), "printed", 376)
    return {
        "lock": details(held, main),
        "test": details(test, main),
        "prior_decision_and_edit_matches": agreement_counts,
        "print_by_document": {
            n: {
                k: summary([r for r in printed if r["doc"] == n], k)
                for k in ["print", "noise", main]
            }
            for n in range(1, 5)
        },
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
