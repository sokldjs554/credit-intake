"""Place each benchmark application between two neighbours. No parameter updates."""

from audit58 import challenge
from .bench import Path, sys, model, load, baseline, infer, json, torch, packet


def run(index, heads, models, cache, out):
    torch.set_num_threads(1)
    s = challenge()
    with (out / "challenge.jsonl").open("x") as f:
        for i, g in enumerate(s["packets"], 1):
            pdf = packet(s, g, cache)
            prior = baseline(pdf, index, heads, models)
            revised = infer(pdf, index, heads, models)
            print(
                json.dumps(dict(packet=i, prior=prior, **revised)), file=f, flush=True
            )
            print("middle", i, flush=True)


if __name__ == "__main__":
    a, b, c, d, root, cache, out = map(Path, sys.argv[1:])
    index, heads, _ = model(a, b, c, d)
    run(index, heads, [load(root, "m" + n) for n in ["56", "57", "58"]], cache, out)
