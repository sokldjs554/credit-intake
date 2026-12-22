"""Adapt the first-page decision, without updating the image encoder."""

import numpy as np
import torch
from torch import nn
from PIL import Image
from stage46.propose import Index


def layout(im):
    # Whitespace and stroke scale in the top of the form. No form-specific coordinates.
    a = np.asarray(im.convert("L"), dtype=np.float32)
    mask = a < 192
    strength = mask.mean(1)
    active = np.nonzero(strength > 0.015)[0]
    if not len(active):
        return np.zeros(11)
    y = int(active[0])
    spans = np.diff(np.flatnonzero(np.diff(np.r_[0, strength[:94] > 0.015, 0]))).astype(float)[::2]
    head = a[y : y + 45]
    top = head < 130
    return np.array(
        [
            min(y, 80) / 80,
            min(20, max(spans, default=0)) / 20,
            min(len(spans), 15) / 15,
            strength[:50].mean(),
            strength[:95].max(),
            top.mean(),
            top[:, :75].mean(),
            top[:, 75:260].mean(),
            top[:, 260:].mean(),
            strength[95:350].mean(),
            strength[-65:].mean(),
        ]
    )


class Head:
    def __init__(self, index, docs):
        imgs = [im for d in docs for im in d]
        x = index.embed(imgs)
        z = np.stack([layout(im) for im in imgs])
        self.mu = z.mean(0)
        self.scale = z.std(0).clip(0.015)
        self.center = x.mean(0)
        y = torch.tensor([float(i == 0) for d in docs for i in range(len(d))])
        self.heads = []
        for use_layout in [False, True]:
            features = self.features(x, z, use_layout)
            head = nn.Linear(features.shape[1], 1)
            nn.init.zeros_(head.weight)
            nn.init.zeros_(head.bias)
            opt = torch.optim.LBFGS(
                head.parameters(), lr=1, max_iter=60, line_search_fn="strong_wolfe"
            )

            def closure():
                opt.zero_grad()
                loss = nn.functional.binary_cross_entropy_with_logits(head(features).flatten(), y)
                loss = loss + 0.001 * head.weight.square().sum()
                loss.backward()
                return loss

            opt.step(closure)
            self.heads.append(head.eval())

    def features(self, x, z, with_layout):
        feats = x - self.center
        if with_layout:
            feats = np.hstack([feats, 0.055 * np.clip((z - self.mu) / self.scale, -3, 3)])
        return torch.tensor(feats, dtype=torch.float32)

    @torch.inference_mode()
    def predict(self, index, images):
        x = index.embed(images)
        z = np.stack([layout(im) for im in images])
        return [
            torch.sigmoid(head(self.features(x, z, i))).flatten().tolist()
            for i, head in enumerate(self.heads)
        ]


def train(weights, refs, extra):
    index = Index(weights, refs)
    base = [p for _, _, p in refs.values()]
    return index, Head(index, base + extra)
