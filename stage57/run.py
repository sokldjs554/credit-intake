"""Real paired inference on public PDFs. Page labels never enter predict()."""

from pathlib import Path
import json, sys, time
from stage55.run import infer, model, render, degraded
from stage56.train import inputs, build, read_packet
from stage56.model import probabilities
from stage56.decision import decide
from .dev import assess
from .train import documents, train
from audit57 import spec


def predict(pdf, images, index, heads, prior, bundle):
    begin = time.perf_counter_ns()
    base = infer(index, heads, pdf)["after"]
    pp = inputs(pdf, images)
    old_scores = probabilities(prior, pp)
    weak = all(not p.header for p in pp)
    old = decide(base, old_scores, weak)[1]
    middle = time.perf_counter_ns()
    result = assess(bundle, pdf, images, old)
    end = time.perf_counter_ns()
    return dict(**result, legacy=base, prior=old_scores, weak=weak), [
        (middle - begin) / 1e6,
        (end - begin) / 1e6,
    ]


def run(c22, c25, weights, past, root, out, mode):
    if mode not in ["test", "repeat"]:
        raise ValueError("mode")
    s = spec()
    out.mkdir(exist_ok=True, parents=True)
    with (out / (mode + ".jsonl")).open("x") as f, (out / (mode + "-ms.jsonl")).open(
        "x"
    ) as times:
        prior, old = build(root / "52", root / "53")
        bundle, log = train(list(documents(root).values()))
        with (out / (mode + "-fit.json")).open("x") as fp:
            json.dump(dict(prior=old, new=log), fp, indent=1)
        print("trained", flush=True)
        index, heads, _ = model(c22, c25, weights, past)
        for i, g in enumerate(s["packets"], 1):
            pdf, ims = read_packet(s, g, root / "57")
            variants = {"original": (pdf, ims)}
            if mode == "test":
                variants["reordered"] = read_packet(s, g[1:] + g[:1], root / "57")
                jpg = degraded(pdf, 5700 + i)[0]
                variants["jpeg"] = jpg, render(jpg)
            for v, (b, im) in variants.items():
                rec, ms = predict(b, im, index, heads, prior, bundle)
                meta = dict(packet=i, variant=v)
                print(json.dumps(dict(**meta, **rec)), file=f, flush=True)
                print(
                    json.dumps(dict(**meta, prior_ms=ms[0], extra_ms=ms[1])),
                    file=times,
                    flush=True,
                )
                print(i, v, flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:-1]), sys.argv[-1])
