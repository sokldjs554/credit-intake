"""Timed from in-memory PDF bytes through final proposals. No oracle input."""

from pathlib import Path
import sys, json, time, fitz, torch
from stage52.continuity import norm
from stage57.run import predict, model, render
from stage57.veto import relation, revise
from .data import packet, spec
from .train import load
from .pipeline import run as infer


def baseline(pdf, index, heads, models):
    rec, _ = predict(pdf, render(pdf), index, heads, *models[:2])
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        tags = relation([norm(p.get_text(sort=True))[:120] for p in doc])
    return revise(rec, tags)


def run(index, heads, models, cache, out):
    torch.set_num_threads(1)
    s = spec()
    out.mkdir(exist_ok=True, parents=True)
    with (out / "results.jsonl").open("x") as f, (out / "timing.jsonl").open("x") as t:
        for j, v in enumerate(["original", "repeat", "reordered"]):
            for i, g in enumerate(s["packets"], 1):
                if j == 2:
                    g = g[1:] + g[:1]
                pdf = packet(s, g, cache)
                if j == 0 and i == 1:
                    for fn in (baseline, infer):
                        fn(pdf, index, heads, models)
                meta = dict(variant=v, packet=i)
                order = ["prior", "after"]
                if (i + j) % 2 == 0:
                    order.reverse()
                rec = {}
                times = {}
                for key in order:
                    fn = baseline if key == "prior" else infer
                    start = time.perf_counter_ns()
                    y = fn(pdf, index, heads, models)
                    times[key] = (time.perf_counter_ns() - start) / 1e6
                    if key == "prior":
                        rec[key] = y
                    else:
                        rec.update(y)
                print(json.dumps(dict(**meta, **rec)), file=f, flush=True)
                print(
                    json.dumps(dict(**meta, order=order, **times)), file=t, flush=True
                )
                print(v, i, flush=True)


if __name__ == "__main__":
    a, b, c, d, root, cache, out = map(Path, sys.argv[1:])
    index, heads, _ = model(a, b, c, d)
    run(index, heads, [load(root, "m" + n) for n in ["56", "57", "58"]], cache, out)
