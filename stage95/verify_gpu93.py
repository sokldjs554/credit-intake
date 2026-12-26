"""Offline validation of a supplemental run. Never changes the frozen report."""
from pathlib import Path
from collections import Counter
from itertools import product
from statistics import median
from hashlib import sha256
import json
import math
import sys

from .score import R, score
from .vlm import rerank, select

SUPPLEMENT = R.parent / "95/gpu93"
CPU = R.parent / "93/vlm.jsonl"
REVISION = "66285546d2b821cf421d4f5eb2576359d3770cd3"


def validate(run, reference):
    if run["complete"] is not True or run["revision"] != REVISION:
        raise ValueError("partial run or different checkpoint")
    if not run["device"] or type(run["peak"]) is not int or run["peak"] <= 0:
        raise ValueError("missing device or peak allocation")
    entries = {}
    for item in run["results"]:
        k = item["packet"]
        if type(k) is not int or k not in reference or k in entries:
            raise ValueError("unexpected or duplicate packet")
        if (type(item["right"]) is not int or
                any(reference[k][field] != item[field] for field in ("right", "pixels"))):
            raise ValueError("page or pixel mismatch")
        ms = item["ms"]
        if type(ms) not in (int, float) or not math.isfinite(ms) or ms <= 0:
            raise ValueError("invalid duration")
        if item["answer"] not in ("START", "CONTINUE", "UNKNOWN"):
            raise ValueError("invalid normalized response")
        entries[k] = item
    if entries.keys() != reference.keys():
        raise ValueError("missing result")
    return entries


def audit(path):
    data = path.read_bytes()
    run = json.loads(data)
    hashes = json.loads((SUPPLEMENT.parent/"manifest.json").read_bytes())
    for p in (CPU, R/"paired.jsonl", R.parent/"93/gpu93.ipynb"):
        if sha256(p.read_bytes()).hexdigest() != hashes[str(p.relative_to(R.parents[1]))]:
            raise ValueError("reference modified")
    cpu = {x["packet"]: x for x in map(json.loads, CPU.read_text().splitlines())}
    gpu = validate(run, cpu)
    original = sorted((x for x in score(R/"paired.jsonl")[1] if x["group"] == "original"),
                      key=lambda x: x["rank"])
    picks = select(original)
    if picks != {k: v["right"] for k, v in cpu.items()} or len(cpu) != 8:
        raise ValueError("invalid selection")
    cap = len(original)//5
    ordered = rerank(original, gpu)
    def key(x):
        return x["packet"], x["right"]
    def stats(queue):
        return {"inside": sum(x["err"] for x in queue[:cap]),
                "outside": sum(x["err"] for x in queue[cap:])}
    # Counterfactual diagnostic, not a set of actual predictions.
    outside_counts = Counter()
    for answers in product(("START", "CONTINUE", "UNKNOWN"), repeat=len(picks)):
        trial = {k: {"right": picks[k], "answer": a} for k,a in zip(picks, answers)}
        outside_counts[str(stats(rerank(original, trial))["outside"])] += 1
    labels = {key(x): x["truth"] for x in original}
    n = len(gpu)
    hold = sum(x["answer"] == "UNKNOWN" for x in gpu.values())
    correct = sum(x["answer"] == ("START" if labels[key(x)] else "CONTINUE")
                  for x in gpu.values())
    dur = [x["ms"] for x in gpu.values()]
    cpu_time = median(x["ms"] for x in cpu.values())
    return dict(source_sha256=sha256(data).hexdigest(), device=run["device"],
                torch=run["torch"], matched=n, peak_allocated_gib=round(run["peak"]/2**30, 4),
                gpu_median_ms=round(median(dur), 4), gpu_sum_ms=round(sum(dur), 3),
                cpu_median_ms=cpu_time, median_ratio=round(cpu_time/median(dur), 3),
                correct=correct, wrong=n-hold-correct, unknown=hold,
                normalized_matches=sum(cpu[k]["answer"] == gpu[k]["answer"] for k in cpu),
                original_edges=len(original), review_cap=cap, before=stats(original),
                after=stats(ordered), ranking_matches_cpu=ordered == rerank(original, cpu),
                selected_errors=sum(x["err"] for x in original if picks.get(x["packet"])==x["right"]),
                counterfactual_outside_histogram=dict(outside_counts),
                remaining=[(x["issuer"], x["right"], x["rank"], i)
                           for i,x in enumerate(ordered, 1) if i > cap and x["err"]])


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv)>1 else SUPPLEMENT/"gpu93-result.json"
    print(json.dumps(audit(path), ensure_ascii=False, indent=2))
