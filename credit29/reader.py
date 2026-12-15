"""Inference only. No document, transaction or registration I/O."""

import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter

import numpy as np
import torch
from torch.nn.functional import ctc_loss

from credit27.compare import collapse
from credit29.train import model, transform


def setup():
    torch.set_num_threads(1)
    torch.set_flush_denormal(True)


def prefix_beam(probs, width=5):
    """CTC prefix search. Prune prefixes, keep all digits and blank per frame."""
    beam = {"": [1.0, 0.0]}
    for row in probs.tolist():
        nxt = defaultdict(lambda: [0.0, 0.0])
        for prefix, (blank, ink) in beam.items():
            mass = blank + ink
            nxt[prefix][0] += mass * row[0]
            for ch, p in zip("0123456789", row[1:], strict=True):
                if prefix.endswith(ch):
                    nxt[prefix][1] += ink * p
                    nxt[prefix + ch][1] += blank * p
                else:
                    nxt[prefix + ch][1] += mass * p
        beam = dict(sorted(nxt.items(), key=lambda x: -sum(x[1]))[:width])
    return next(iter(beam))


def sequence_score(logits, text):
    if not text:
        return 0.0
    target = torch.tensor([int(c) + 1 for c in text])
    loss = ctc_loss(
        (logits / 1.6).log_softmax(-1)[:, None, :],
        target,
        [len(logits)],
        [len(text)],
        reduction="sum",
    )
    return (-loss).exp().item()


def metadata(name, cache, reports):
    if name in ("clean", "noise"):
        path = Path("records/27") / (name + ".pt")
        config = {"arch": "base", "mode": "original"}
        digest = sha256(path.read_bytes()).hexdigest()
    else:
        path = cache / (name + ".pt")
        lines = (reports / (name + ".jsonl")).read_text().splitlines()
        config = json.loads(lines[0])["config"]
        digest = json.loads(lines[-1])["sha256"]
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("checkpoint digest mismatch")
    return path, {
        "arch": config["arch"],
        "mode": config["mode"],
        "sha256": digest,
        "bytes": path.stat().st_size,
    }


class Reader:
    def __init__(self, name, cache, reports, expected=None):
        path, self.info = metadata(name, cache, reports)
        if expected and any(
            expected[k] != self.info[k] for k in ("sha256", "mode", "arch")
        ):
            raise ValueError("changed after selection")
        self.net = model(self.info["arch"]).eval()
        self.net.load_state_dict(
            torch.load(path, map_location="cpu", weights_only=True)
        )
        self.info["params"] = sum(p.numel() for p in self.net.parameters())
        self.read(np.zeros((40, 100), np.uint8))

    @torch.inference_mode()
    def read(self, image, decoder="greedy"):
        start = perf_counter()
        a = transform(image, self.info["mode"])
        logits = self.net(torch.from_numpy(a)[None, None])[0]
        p = logits.softmax(-1)
        scores, ids = p.max(-1)
        text, conf = collapse(ids.tolist(), scores.tolist())
        if decoder == "beam":
            text = prefix_beam(p.numpy())
        return text, conf, logits, (perf_counter() - start) * 1000


def agreement(first, second):
    if not first[0] or first[0] != second[0]:
        return -1.0
    return min(sequence_score(first[2], first[0]), sequence_score(second[2], second[0]))


def frozen(cache, reports, names=None):
    setup()
    policy = json.loads((reports / "freeze.json").read_text())
    if (
        policy["temperature"] != 1.6
        or policy["strict"] is not True
        or policy["decoder"] not in ("greedy", "beam")
        or not 0 <= policy["threshold"] <= 1
    ):
        raise ValueError("unsupported policy")
    names = names or ["noise", *policy["pair"]]
    nets = {n: Reader(n, cache, reports, policy["models"][n]) for n in names}
    return policy, nets


def predict(image, nets, policy):
    a, b = policy["pair"]
    results = {
        n: net.read(image, policy["decoder"] if n == a else "greedy")
        for n, net in nets.items()
    }
    start = perf_counter()
    confidence = agreement(results[a], results[b])
    text = results[a][0] if confidence > policy["threshold"] else ""
    ms = results[a][3] + results[b][3] + 1000 * (perf_counter() - start)
    outputs = {n: (r[0], r[3]) for n, r in results.items()}
    outputs["review"] = text, ms
    return outputs
