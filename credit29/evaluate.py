"""Select on development, calibrate on disjoint amounts, then compare exactly once."""

import argparse
import json
from collections import Counter
from pathlib import Path
from time import perf_counter

import numpy as np
from rapidfuzz.distance import Levenshtein

from credit27.compare import candidate
from credit29.data import load
from credit29.reader import Reader, agreement, frozen, setup

NAMES = ["clean", "noise", "raw", "paper", "rawaug", "aug", "scratch", "res"]


def result(y, text, ms):
    return [
        "hold" if not text else "correct" if text == y else "wrong",
        Levenshtein.distance(y, text),
        round(ms, 4),
    ]


def summary(rows, key):
    counts = Counter(r[key][0] for r in rows)
    chars = sum(r["digits"] for r in rows)
    edits = sum(r[key][1] for r in rows)
    ms = [r[key][2] for r in rows]
    return {
        "n": len(rows),
        "correct": counts["correct"],
        "wrong": counts["wrong"],
        "hold": counts["hold"],
        "em": round(counts["correct"] / len(rows), 6),
        "edits": edits,
        "chars": chars,
        "cer": round(edits / chars, 6),
        "p50": round(float(np.median(ms)), 4),
        "p95": round(float(np.percentile(ms, 95)), 4),
    }


def dump(out, name, obj):
    with (out / (name + ".json")).open("x") as f:
        print(json.dumps(obj, indent=2), file=f)


def report(out, name, rows, keys):
    with (out / (name + "-rows.jsonl")).open("x") as f:
        for r in rows:
            print(json.dumps(r, separators=(",", ":")), file=f)
    metrics = {k: summary(rows, k) for k in keys}
    dump(out, name, metrics)
    return metrics


def develop(root, cache, out):
    setup()
    nets = {name: Reader(name, cache, out) for name in NAMES}
    dev = load(root, cache, "dev")
    rows, ops = [], {k: Counter() for k in nets}
    for bank, i, im, y in dev:
        row = {"source": bank, "index": i, "digits": len(y)}
        for k, net in nets.items():
            text, _, _, ms = net.read(im)
            row[k] = result(y, text, ms)
            ops[k].update(x.tag for x in Levenshtein.editops(y, text))
        rows.append(row)

    def rank(k):
        s = summary(rows, k)
        return -s["correct"], s["edits"]

    first = min(nets, key=rank)
    second = min(
        (k for k in nets if nets[k].info["mode"] != nets[first].info["mode"]), key=rank
    )
    for r, (_, _, im, y) in zip(rows, dev, strict=True):
        text, _, _, ms = nets[first].read(im, "beam")
        r["beam"] = result(y, text, ms)
    decoder = "beam" if rank("beam") < rank(first) else "greedy"
    report(out, "dev", rows, [*nets, "beam"])
    dump(out, "operations", ops)
    cal = []
    for bank, i, im, y in load(root, cache, "cal"):
        a, b = nets[first].read(im, decoder), nets[second].read(im)
        confidence = agreement(a, b)
        cal.append(
            {
                "source": bank,
                "index": i,
                "digits": len(y),
                "score": confidence,
                "same": a[0] == b[0],
                "exact": a[0] == y,
            }
        )
    threshold = max([0.0] + [r["score"] for r in cal if not r["exact"]])
    accepted = [r for r in cal if r["score"] > threshold]
    policy = {
        "pair": [first, second],
        "decoder": decoder,
        "threshold": threshold,
        "strict": True,
        "temperature": 1.6,
        "cal": len(cal),
        "retained": len(accepted),
        "wrong": sum(not r["exact"] for r in accepted),
        "models": {n: net.info for n, net in nets.items()},
    }
    dump(out, "cal", cal)
    dump(out, "selection", policy)
    print(first, decoder, second, threshold, len(accepted))


def freeze(cache, out):
    setup()
    policy = json.loads((out / "selection.json").read_text())
    winner = policy["pair"][0]

    def config(k):
        return json.loads((out / (k + ".jsonl")).read_text().splitlines()[0])["config"]

    for bank in "ab":
        name = "cross" + bank
        cfg = config(name)
        if cfg["source"] != bank or any(
            cfg[k] != config(winner)[k]
            for k in ("arch", "epochs", "mode", "augment", "scratch", "lr", "seed")
        ):
            raise ValueError("cross-source training setup mismatch")
        policy["models"][name] = Reader(name, cache, out).info
    dump(out, "freeze", policy)


def evaluate(root, cache, out, split):
    policy = json.loads((out / "freeze.json").read_text())
    a, b = policy["pair"]
    names = (
        NAMES + ["crossa", "crossb"] if split == "lock" else ["clean", "noise", a, b]
    )
    policy, nets = frozen(cache, out, names)
    rows = []
    for bank, i, im, y in load(root, cache, split):
        row = {"source": bank, "index": i, "digits": len(y)}
        runs = {}
        for name, net in nets.items():
            if name == "cross" + bank:
                continue
            k = "cross" if name.startswith("cross") else name
            runs[k] = net.read(im, policy["decoder"] if k in (a, "cross") else "greedy")
            text, _, _, ms = runs[k]
            row[k] = result(y, text, ms)
        start = perf_counter()
        old = candidate(runs["clean"], runs["noise"])
        row["old"] = result(
            y,
            old,
            runs["clean"][3] + runs["noise"][3] + 1000 * (perf_counter() - start),
        )
        start = perf_counter()
        score = agreement(runs[a], runs[b])
        review = runs[a][0] if score > policy["threshold"] else ""
        row["review"] = result(
            y, review, runs[a][3] + runs[b][3] + 1000 * (perf_counter() - start)
        )
        # Fixed controls to separate the new model, decoder and rejection policy.
        greedy = nets[a].read(im) if policy["decoder"] == "beam" else runs[a]
        row["greedy"] = result(y, greedy[0], greedy[3])
        start = perf_counter()
        same_rule = candidate(greedy, runs[b])
        row["path95"] = result(
            y, same_rule, greedy[3] + runs[b][3] + 1000 * (perf_counter() - start)
        )
        row["agree"] = score >= 0
        row["legacy_agree"] = (
            bool(runs["noise"][0]) and runs["noise"][0] == runs["clean"][0]
        )
        rows.append(row)
    keys = [*runs, "old", "review", "greedy", "path95"]
    report(out, split, rows, keys)
    dump(
        out,
        split + "-by-source",
        {
            s: {k: summary([r for r in rows if r["source"] == s], k) for k in keys}
            for s in "ab"
        },
    )
    print(split, len(rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("cache", type=Path)
    p.add_argument("reports", type=Path)
    p.add_argument("step", choices=["develop", "freeze", "lock", "test"])
    args = p.parse_args()
    if args.step == "develop":
        develop(args.root, args.cache, args.reports)
    elif args.step == "freeze":
        freeze(args.cache, args.reports)
    else:
        evaluate(args.root, args.cache, args.reports, args.step)
