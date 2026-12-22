"""Fit on 52/53. Only features from the merged PDF reach inference."""

from pathlib import Path
import json, sys, time

import torch
from stage55.run import infer as old_infer
from stage53.run import model, render
from stage53.marks import degraded
from .model import probabilities, features, forward
import numpy as np
from .train import build, dev, inputs, read_packet
from .decision import decide
from audit56 import spec


def predict(bundle, pdf, images):
    return probabilities(bundle, inputs(pdf, images))


def run(c22, c25, weights, past, c52, c53, c54, source, out, mode):
    out.mkdir(parents=True, exist_ok=True)
    target = out / (mode + ".jsonl")
    if target.exists():
        raise FileExistsError(target)
    bundle, log = build(c52, c53)
    log["dev"] = dev(bundle, c54)
    logpath = out / ("training-" + mode + ".json")
    with logpath.open("x") as f:
        json.dump(log, f, indent=1)
    print("trained", log["docs"], log["pages"], flush=True)
    index, heads, _ = model(c22, c25, weights, past)
    s = spec()
    if mode == "test":
        for n, (mu, scale, net) in enumerate(bundle):
            torch.save(dict(center=mu, scale=scale, model=net.state_dict()), out / f"local-{n}.pt")
    with target.open("x") as f:
        for i, g in enumerate(s["packets"], 1):
            native, ims = read_packet(s, g, source)
            variants = {"original": (native, ims)}
            if mode == "test":
                variants["reordered"] = read_packet(s, g[1:] + g[:1], source)
                jpg = degraded(native, 5600 + i)[0]
                variants["jpeg"] = (jpg, render(jpg))
            for variant, (pdf, images) in variants.items():
                start = time.perf_counter()
                base = old_infer(index, heads, pdf)["after"]
                middle = time.perf_counter()
                pages = inputs(pdf, images)
                q = probabilities(bundle, pages)
                weak = all(not p.header for p in pages)
                single, mix = decide(base, q, weak)
                end = time.perf_counter()
                if mode == "test" and variant == "original":
                    z = torch.from_numpy(
                        np.stack([features(a, b) for a, b in zip(pages, pages[1:])])
                    )
                    ns = []
                    for _ in range(15):
                        t = time.perf_counter_ns()
                        again = forward(bundle, z)
                        ns.append(time.perf_counter_ns() - t)
                        if again != q:
                            raise ValueError("score drift")
                    with (out / "times.jsonl").open("a") as trace:
                        print(
                            json.dumps(
                                dict(
                                    packet=i,
                                    baseline_ms=round(1000 * (middle - start), 4),
                                    added_ms=round(1000 * (end - middle), 4),
                                    head_ms=[round(a / 1e6, 5) for a in ns],
                                )
                            ),
                            file=trace,
                        )
                print(
                    json.dumps(
                        dict(
                            packet=i,
                            variant=variant,
                            before=base,
                            raw=single,
                            after=mix,
                            scores=q,
                            images_only=weak,
                        )
                    ),
                    file=f,
                    flush=True,
                )
                print(i, variant, flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 11 or sys.argv[-1] not in ("test", "repeat"):
        raise SystemExit("ref22 ref25 weights past 52 53 54 56 out test|repeat")
    run(*map(Path, sys.argv[1:-1]), sys.argv[-1])
