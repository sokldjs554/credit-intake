"""Compare the actual synthetic generator and real development crops only."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

import cv2
import numpy as np
import torch
from rapidfuzz.distance import Levenshtein

from credit27.digits import MNIST, synth
from credit29.data import load
from credit29.reader import Reader, setup
from credit29.train import decode, transform


def measure(samples, net):
    x = np.stack([im for im, y in samples])
    ys = [y for im, y in samples]
    pred = []
    with torch.inference_mode():
        for chunk in np.array_split(x, 16):
            pred.extend(decode(net(torch.from_numpy(chunk[:, None]))))
    return {
        "n": len(ys),
        "lengths": Counter(map(len, ys)),
        "zero_fraction": sum(y.count("0") for y in ys) / sum(map(len, ys)),
        "mean_ink_fraction": float((x > 0.5).mean()),
        "mean_active_columns": float((x.max(1) > 0.5).sum(1).mean()),
        "mean_output_length": float(np.mean(list(map(len, pred)))),
        "correct": sum(a == b for a, b in zip(pred, ys)),
        "cer": sum(Levenshtein.distance(a, b) for a, b in zip(pred, ys))
        / sum(map(len, ys)),
    }


def compare(root, cache, path):
    if sha256(path.read_bytes()).hexdigest() != MNIST:
        raise ValueError("archive mismatch")
    setup()
    net = Reader("noise", cache, None).net
    real = [(transform(im, "original"), y) for _, _, im, y in load(root, cache, "dev")]
    data = np.load(path, allow_pickle=False)
    crops = []
    for image in data["x_test"]:
        x, y, w, h = cv2.boundingRect((image > 40).astype("uint8"))
        crops.append(image[y : y + h, x : x + w])
    rng = np.random.default_rng(2907)
    fake = []
    for _ in real:
        im, labels = synth(rng, crops, data["y_test"], True)
        fake.append((im.astype(np.float32) / 255, "".join(str(i - 1) for i in labels)))
    return {"real": measure(real, net), "mnist": measure(fake, net)}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("root", "cache", "path"):
        p.add_argument(arg, type=Path)
    print(json.dumps(compare(**vars(p.parse_args())), indent=2))
