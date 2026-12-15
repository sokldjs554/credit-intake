"""Isolated synthetic training. This module never opens the check corpus."""
import argparse
import hashlib
import json
import time
from pathlib import Path

import cv2
import numpy as np
import torch
from torch import nn

SEED = 2701
HEIGHT, WIDTH = 32, 160
MNIST = "731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1"


class AmountNet(nn.Module):
    def __init__(self):
        super().__init__()
        layers = []
        prev = 1
        for channels, pool in [(16, 2), (32, 2), (48, (2, 1)), (64, (2, 1))]:
            layers.extend([nn.Conv2d(prev, channels, 3, padding=1, bias=False),
                           nn.BatchNorm2d(channels), nn.ReLU(), nn.MaxPool2d(pool)])
            prev = channels
        self.conv = nn.Sequential(*layers)
        self.rnn = nn.GRU(128, 64, bidirectional=True, batch_first=True)
        self.head = nn.Linear(128, 11)

    def forward(self, x):
        feats = self.conv(x).flatten(1, 2).transpose(1, 2)
        return self.head(self.rnn(feats)[0])


def synth(rng, crops, labels, noisy):
    """Compose digits on a variable-width canvas, without any check pixels."""
    n = int(rng.integers(3, 9))
    ids = rng.integers(len(labels), size=n)
    canvas = np.zeros((40, 260), np.uint8)
    x = 4
    for idx in ids:
        digit = crops[idx]
        h = int(rng.integers(22, 32))
        w = int(np.clip(h * digit.shape[1] / digit.shape[0] * rng.uniform(.7, 1.15), 6, 26))
        y = int((40 - h) // 2 + rng.integers(-3, 4))
        dest = canvas[y:y+h, x:x+w]
        np.maximum(dest, cv2.resize(digit, (w, h)), out=dest)
        x += w + int(rng.integers(-2 if noisy else 1, 6))
    a = canvas[:, :x+4].copy()
    if noisy:
        if rng.random() < .6:
            y = int(rng.choice([3, 35]))
            cv2.line(a, (0, y), (x+4, y+int(rng.integers(-3, 4))), int(rng.integers(50, 255)), 1)
        if rng.random() < .6:
            for i in range(x-4, 0, -55):
                cv2.circle(a, (i, 32), 1, 230, -1)
        if rng.random() < .45:
            a = cv2.erode(a, np.ones((2, 2), np.uint8))
        m = cv2.getRotationMatrix2D((x/2, 20), rng.uniform(-4, 4), 1)
        a = cv2.warpAffine(a, m, (x+4, 40))
        a = np.clip(a * rng.uniform(.65, 1.15) + rng.normal(10, 16, a.shape), 0, 255).astype('uint8')
    out = np.zeros((HEIGHT, WIDTH), np.uint8)
    w = min(WIDTH, int(a.shape[1] * rng.uniform(.65, 1.05)))
    out[:, :w] = cv2.resize(a, (w, HEIGHT), interpolation=cv2.INTER_AREA)
    return out, labels[ids].astype('int64') + 1


def train(path, save, steps, noisy):
    if hashlib.sha256(path.read_bytes()).hexdigest() != MNIST:
        raise ValueError("Unexpected MNIST archive")
    torch.set_num_threads(3)
    torch.manual_seed(SEED)
    rng = np.random.default_rng(SEED)
    data = np.load(path, allow_pickle=False)
    labels = data['y_train']
    crops = []
    for image in data['x_train']:
        x, y, w, h = cv2.boundingRect((image > 40).astype('uint8'))
        crops.append(image[y:y+h, x:x+w])
    net = AmountNet().to(memory_format=torch.channels_last)
    opt = torch.optim.AdamW(net.parameters(), lr=.002)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, .003, steps, pct_start=.1)
    criterion = nn.CTCLoss(blank=0)
    start = time.perf_counter()
    for i in range(1, steps+1):
        images, ys = zip(*(synth(rng, crops, labels, noisy) for _ in range(40)))
        logits = net(torch.from_numpy(np.stack(images))[:, None].float()/255)
        loss = criterion(logits.log_softmax(-1).transpose(0, 1), torch.from_numpy(np.concatenate(ys)),
                         torch.full((len(ys),), logits.size(1)), torch.tensor(list(map(len, ys))))
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 5.)
        opt.step()
        sched.step()
        if i == 1 or i % 100 == 0 or i == steps:
            print(json.dumps(dict(step=i, batch_loss=loss.item(), seconds=round(time.perf_counter()-start, 2),
                                  seed=SEED, noisy=noisy, steps=steps)), flush=True)
    torch.save(net.state_dict(), save)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mnist', type=Path)
    p.add_argument('save')
    p.add_argument('--steps', type=int, default=2000)
    p.add_argument('--noisy', action='store_true')
    args = p.parse_args()
    train(args.mnist, args.save, args.steps, args.noisy)
