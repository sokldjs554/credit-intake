"""Learn transitions from adjacent body pages and across-document pairs."""

import numpy as np
import torch
from torch import nn
from .learn import layout


def thumbnail(im):
    gray = np.asarray(im.convert("L").resize((64, 88)))
    return np.clip(255.0 - gray, 0, 120) / 120


def features(index, images, keys=None):
    x = index.embed(images) if keys is None else keys
    return (
        x,
        np.stack([layout(im) for im in images]),
        np.stack([thumbnail(im) for im in images]).astype("float32"),
    )


def cosine(a, b):
    x = a.reshape(len(a), -1)
    y = b.reshape(len(b), -1)
    return (x * y).sum(1) / np.maximum(np.linalg.norm(x, axis=1) * np.linalg.norm(y, axis=1), 1e-6)


def pairs(sizes):
    first = np.cumsum([0] + list(sizes[:-1]))
    last = first + sizes - 1
    positive = [
        (end, start) for i, end in enumerate(last) for j, start in enumerate(first) if i != j
    ]
    negative = [(k, k + 1) for lo, hi in zip(first, last) for k in range(lo, hi)]
    both = negative + positive
    return np.asarray(both).T, np.r_[np.zeros(len(negative)), np.ones(len(positive))]


def attributes(feats, l, r):
    x, z, a = feats
    columns = [
        cosine(m[l], m[r])
        for m in (x[:, :512], x[:, 512:], a, a[:, :16], a[:, -12:], a.mean(1), a.mean(2))
    ]
    columns.extend([a[l, -j:].mean((1, 2)) for j in (9, 18, 32)])
    columns.extend([a[r, :j].mean((1, 2)) for j in (5, 12, 24)])
    return np.column_stack(columns + [z[r], np.abs(z[l] - z[r])])


class PairHead:
    def __init__(self, feats, sizes, k=1):
        (l, r), y = pairs(np.asarray(sizes))
        a = attributes(feats, l, r)
        self.mu = a.mean(0)
        self.std = a.std(0).clip(0.001)
        self.center = feats[0].mean(0)
        self.k = k
        matrix = self.matrix(a, feats[0][r])
        labels = torch.tensor(y, dtype=torch.float32)
        weights = torch.where(labels == 1, 0.5 / y.sum(), 0.5 / (len(y) - y.sum())).float()
        self.head = nn.Linear(matrix.shape[1], 1)
        nn.init.zeros_(self.head.weight)
        nn.init.zeros_(self.head.bias)
        optim = torch.optim.LBFGS(
            self.head.parameters(), line_search_fn="strong_wolfe", max_iter=50
        )

        def closure():
            optim.zero_grad()
            pred = self.head(matrix).flatten()
            cost = nn.functional.binary_cross_entropy_with_logits(
                pred, labels, weight=weights, reduction="sum"
            )
            loss = cost + 0.01 * self.head.weight.square().sum()
            loss.backward()
            return loss

        optim.step(closure)
        self.head.eval()

    def matrix(self, a, x):
        scaled = np.clip((a - self.mu) / self.std, -4, 4)
        both = np.hstack([scaled, (x - self.center) * self.k]) if self.k else scaled
        return torch.tensor(both, dtype=torch.float32)

    @torch.inference_mode()
    def predict(self, feats):
        if len(feats[0]) == 1:
            return []
        l = np.arange(len(feats[0]) - 1)
        a = attributes(feats, l, l + 1)
        return torch.sigmoid(self.head(self.matrix(a, feats[0][1:]))).flatten().tolist()
