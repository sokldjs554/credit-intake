"""One pass over the public test crops. No update, search or adaptation."""
import argparse
import json
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
from PIL import Image
import torch

from credit27.checks import cases, score
from credit27.digits import AmountNet, HEIGHT, WIDTH
from serving.form_rotation import straighten


def prepare(page):
    gray = np.asarray(page)
    low, high = np.percentile(gray, (2, 95))
    ink = np.clip((high-gray) / max(1., high-low), 0, 1).astype('float32')
    width = max(1, min(WIDTH, round(page.width * HEIGHT/page.height)))
    out = np.zeros((HEIGHT, WIDTH), np.float32)
    out[:, :width] = cv2.resize(ink, (width, HEIGHT), interpolation=cv2.INTER_AREA)
    return torch.from_numpy(out)[None, None]


def collapse(ids, scores):
    result, conf = '', []
    previous = 0
    for token, prob in zip(ids, scores, strict=True):
        if token and token != previous:
            result += str(token-1)
            conf.append(prob)
        previous = token
    return result, min(conf, default=0.)


def candidate(a, b):
    return a[0] if a[0] == b[0] and min(a[1], b[1]) >= .95 else ''


def read(net, page):
    probs, ids = net(prepare(page))[0].softmax(-1).max(-1)
    return collapse(ids.tolist(), probs.tolist())


@torch.inference_mode()
def run(root, weights, out):
    torch.set_num_threads(1)
    nets = []
    for name in ('clean', 'noise'):
        net = AmountNet()
        net.load_state_dict(torch.load(weights/(name+'.pt'), map_location='cpu', weights_only=True))
        nets.append(net.eval())
    with out.open('x') as f:
        for bank, i, path, truth, dup in cases(root):
            with Image.open(path) as im:
                page = im.convert('L')
            gray = np.asarray(page)
            row = dict(bank=bank, row=i, digits=len(truth), duplicate=dup,
                       contrast=round(float(np.ptp(np.percentile(gray, (2, 95))))),
                       width=page.width, height=page.height)
            for name, net in zip(('clean', 'noise', 'straight'), (*nets, nets[1]), strict=True):
                t = perf_counter()
                if name == 'straight':
                    page, row['angle'] = straighten(page)
                pred = read(net, page)
                row[name] = score(pred[0], truth, t)
                if name == 'clean':
                    first = pred
                elif name == 'noise':
                    row['review'] = score(candidate(first, pred), truth, t)
                    row['review'][2] = round(row['clean'][2] + row['review'][2], 3)
            print(json.dumps(row, separators=(',', ':')), file=f)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for key in ('root', 'weights', 'out'):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    run(args.root, args.weights, args.out)
