"""Research-only transfer to real numeric crops. Outputs stay in a private directory."""

import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import torch
from PIL import Image
from rapidfuzz.distance import Levenshtein
from torch import nn

from credit27.compare import collapse, prepare
from credit27.digits import AmountNet
from credit29.data import load

SEED = 2907


def flatten_ink(gray):
    # Estimate the paper tone with a morphological closing. Subtract line response
    # only where a long horizontal rule spans a substantial part of the crop.
    h, w = gray.shape
    k = max(5, int(0.38 * h) | 1)
    paper = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    ink = cv2.subtract(paper, gray).astype(np.float32)
    line = cv2.morphologyEx(
        ink, cv2.MORPH_OPEN, np.ones((1, max(15, w // 3)), np.uint8)
    )
    ink = np.maximum(ink - 0.85 * line, 0)
    hi = max(20.0, float(np.percentile(ink, 99)))
    return np.clip((ink / hi - 0.09) * 1.15, 0, 1)


def transform(gray, mode):
    if mode == "original":
        return prepare(Image.fromarray(gray))[0, 0].numpy()
    ink = flatten_ink(gray)
    h, w = gray.shape
    width = min(152, max(40, round(40 * w / h)))
    out = np.zeros((32, 160), np.float32)
    out[:, 4 : 4 + width] = cv2.resize(ink, (width, 32), interpolation=cv2.INTER_AREA)
    return out


def jitter(a, rng):
    h, w = a.shape
    u = rng.uniform
    m = np.array(
        [[u(0.87, 1.06), u(-0.22, 0.22), 0], [u(-0.035, 0.035), u(0.83, 1.06), 0]]
    )
    mid = np.array([min(w / 2, np.count_nonzero(a.max(0) > 0.2) / 2), h / 2])
    m[:, 2] = mid - m[:, :2] @ mid + [u(-1, 2), u(-2, 2)]
    a = cv2.warpAffine(a, m, (w, h))
    if rng.random() < 0.35:
        thick = cv2.dilate(a, np.ones((2, 2), np.uint8))
        a = cv2.addWeighted(a, 0.55, thick, 0.45, 0)
    if rng.random() < 0.15:
        a = cv2.GaussianBlur(a, (3, 3), 0.65)
    return a * u(0.8, 1.1)


class Residual(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.path = nn.Sequential(
            nn.Conv2d(c, c, 3, padding=1, bias=False),
            nn.BatchNorm2d(c),
            nn.ReLU(),
            nn.Conv2d(c, c, 3, padding=1, bias=False),
            nn.BatchNorm2d(c),
        )

    def forward(self, x):
        return torch.relu(x + self.path(x))


def model(arch):
    net = AmountNet()
    if arch == "res":
        net.conv = nn.Sequential(
            *list(net.conv)[:8],
            Residual(32),
            *list(net.conv)[8:12],
            Residual(48),
            *list(net.conv)[12:],
            Residual(64),
            nn.Dropout2d(0.1),
        )
        net.rnn = nn.GRU(128, 96, bidirectional=True, batch_first=True)
        net.head = nn.Linear(192, 11)
    return net


def new_net(arch, warm):
    net = model(arch)
    if warm:
        state = torch.load(
            Path("records/27/noise.pt"), map_location="cpu", weights_only=True
        )
        if arch == "base":
            net.load_state_dict(state)
        else:
            layers = [
                m for m in net.conv if not isinstance(m, (Residual, nn.Dropout2d))
            ]
            nn.Sequential(*layers).load_state_dict(
                {k[5:]: v for k, v in state.items() if k.startswith("conv.")}
            )
    return net


def decode(p):
    return [
        collapse(ids.tolist(), scores.tolist())[0]
        for scores, ids in zip(*p.softmax(-1).max(-1), strict=True)
    ]


@torch.inference_mode()
def validate(net, dev, device):
    net.eval()
    pred = []
    for start in range(0, len(dev), 32):
        x = np.stack([a for a, y in dev[start : start + 32]])
        pred.extend(decode(net(torch.from_numpy(x[:, None]).to(device)).cpu()))
    ys = [y for a, y in dev]
    return {
        "n": len(dev),
        "correct": sum(x == y for x, y in zip(pred, ys)),
        "cer": round(
            sum(Levenshtein.distance(x, y) for x, y in zip(pred, ys))
            / sum(map(len, ys)),
            6,
        ),
    }


def train(args):
    torch.set_num_threads(args.threads)
    torch.set_flush_denormal(True)
    torch.manual_seed(args.seed)
    rng = np.random.default_rng(args.seed)

    def pairs(part):
        return [
            (transform(im, args.mode), y)
            for b, i, im, y in load(args.root, args.cache, part, args.source)
        ]

    data, dev = pairs("train"), pairs("dev")
    net = new_net(args.arch, not args.scratch).to(
        args.device, memory_format=torch.channels_last
    )
    opt = torch.optim.AdamW(net.parameters(), lr=args.lr, weight_decay=0.01)
    schedule = torch.optim.lr_scheduler.OneCycleLR(
        opt,
        args.lr,
        epochs=args.epochs,
        steps_per_epoch=(len(data) + 31) // 32,
        pct_start=0.10,
    )
    criterion = nn.CTCLoss()
    best = (-1, -100)
    path = args.cache / (args.name + ".pt")
    print(json.dumps({"config": vars(args), "n": len(data)}, default=str), flush=True)
    start = perf_counter()
    for epoch in range(1, args.epochs + 1):
        indices = rng.permutation(len(data))
        net.train()
        total = 0
        for j in range(0, len(data), 32):
            batch = [data[i] for i in indices[j : j + 32]]
            x = np.stack([jitter(a, rng) if args.augment else a for a, y in batch])
            labels = torch.tensor(
                [int(ch) + 1 for a, y in batch for ch in y], device=args.device
            )
            logits = net(torch.from_numpy(x[:, None]).to(args.device))
            loss = criterion(
                logits.log_softmax(-1).transpose(0, 1),
                labels,
                torch.full((len(batch),), logits.shape[1]),
                torch.tensor([len(y) for a, y in batch]),
            )
            if not torch.isfinite(loss):
                raise ValueError("nonfinite training loss")
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 5.0)
            opt.step()
            schedule.step()
            total += loss.item() * len(batch)
        metrics = validate(net, dev, args.device)
        quality = metrics["correct"], -metrics["cer"]
        if quality > best:
            torch.save(net.state_dict(), path)
            best = quality
        print(
            json.dumps(
                {
                    "epoch": epoch,
                    "loss": round(total / len(data), 5),
                    "dev": metrics,
                    "elapsed_s": round(perf_counter() - start, 2),
                }
            ),
            flush=True,
        )
    print(
        json.dumps(
            {
                "best_correct": best[0],
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("cache", type=Path)
    p.add_argument("name")
    p.add_argument("--source", choices=["a", "b", "ab"], default="ab")
    p.add_argument("--mode", choices=["original", "paper"], default="paper")
    p.add_argument("--arch", choices=["base", "res"], default="base")
    p.add_argument("--lr", type=float, default=0.0015)
    p.add_argument("--augment", action="store_true")
    p.add_argument("--scratch", action="store_true")
    p.add_argument("--epochs", type=int, default=14)
    p.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    p.add_argument("--threads", type=int, default=3)
    p.add_argument("--seed", type=int, default=SEED)
    train(p.parse_args())
