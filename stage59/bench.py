"""Paired inference using a single execution of the frozen stage 58 processor."""

from pathlib import Path
import sys, json, time, torch
from stage58.pipeline import run as original
from .data import packet
from stage58.train import load
from stage53.run import model
from audit58 import spec as development
from .policy import extract, decide


def infer(pdf, index, heads, models):
    start = time.perf_counter_ns()
    native = []
    r = original(pdf, index, heads, models, observe_text=native.extend)
    prior = time.perf_counter_ns()
    obs = extract(native)
    y = decide(r, obs)
    end = time.perf_counter_ns()
    return dict(base=r, obs=obs, after=y), dict(
        shared_ms=(prior - start) / 1e6,
        extra_ms=(end - prior) / 1e6,
        total_ms=(end - start) / 1e6,
    )


def run(index, heads, models, mode, cache, out):
    if mode == "dev":
        s = development()
    elif mode == "test":
        from audit59 import spec

        s = spec()
    else:
        raise ValueError(mode)
    torch.set_num_threads(1)
    out.mkdir(exist_ok=True, parents=True)
    variants = ["original"] if mode == "dev" else ["original", "repeat", "reordered"]
    with (out / (mode + ".jsonl")).open("x") as f, (out / (mode + "-ms.jsonl")).open(
        "x"
    ) as t:
        for v in variants:
            for i, g in enumerate(s["packets"], 1):
                if v == "reordered":
                    g = g[1:] + g[:1]
                pdf = packet(s, g, cache)
                r, ms = infer(pdf, index, heads, models)
                meta = dict(packet=i, variant=v)
                print(json.dumps(dict(**meta, **r)), file=f, flush=True)
                print(json.dumps(dict(**meta, **ms)), file=t, flush=True)
                print(mode, v, i, flush=True)


if __name__ == "__main__":
    a, b, c, d, root, cache, out = map(Path, sys.argv[1:8])
    index, heads, _ = model(a, b, c, d)
    run(
        index,
        heads,
        [load(root, "m" + n) for n in ["56", "57", "58"]],
        sys.argv[8],
        cache,
        out,
    )
