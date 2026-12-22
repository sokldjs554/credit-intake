"""Local learned model only. Output page indices and scores; never register a proposal."""

from pathlib import Path
import sys, hashlib, json
import torch
from stage53.run import render
from .model import probabilities, network
from .train import inputs


def load(folder):
    manifest = json.loads((folder / "training-test.json").read_bytes())
    if [a["seed"] for a in manifest["models"]] != [56, 156, 256]:
        raise ValueError("incomplete ensemble")
    bundle = []
    for i, expected in enumerate(manifest["models"]):
        state = torch.load(folder / f"local-{i}.pt", map_location="cpu", weights_only=True)
        net = network(manifest["shape"][1])
        net.load_state_dict(state["model"])
        h = hashlib.sha256()
        for t in (state["center"], state["scale"], *net.parameters()):
            h.update(t.detach().numpy().tobytes())
        if h.hexdigest() != expected["digest"]:
            raise ValueError("weight mismatch")
        bundle.append((state["center"], state["scale"], net.eval()))
    return bundle


def predict(folder, b):
    if not b.startswith(b"%PDF-") or len(b) > 25 * 1024**2:
        raise ValueError("PDF input")
    bundle = load(folder)
    pages = inputs(b, render(b))
    probs = probabilities(bundle, pages)
    return dict(
        mode="standalone",
        registration=False,
        pages=len(pages),
        scores=probs,
        starts=[1] + [i for i, q in enumerate(probs, 2) if q >= 0.5],
        review=[i for i, q in enumerate(probs, 2) if q >= 0.2],
    )


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("local training output folder and PDF required")
    with Path(sys.argv[2]).open("rb") as f:
        print(json.dumps(predict(Path(sys.argv[1]), f.read(25 * 1024**2 + 1))))
