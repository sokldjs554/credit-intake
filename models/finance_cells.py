"""Two independent crop models. Neither model receives a page index or row order."""
import numpy as np
from PIL import Image
from torch import nn

FIELDS = ('기타', '순영업수익', '이자이익', '비이자이익')


def encode(gray):
    ink = np.maximum(0, 232 - gray.astype(np.float32))
    yy, xx = np.where(ink > 51)
    if not len(xx):
        return np.zeros((1, 20, 80), dtype=np.float32)
    roi = ink[yy.min():yy.max()+1, xx.min():xx.max()+1]
    roi /= max(1, roi.max())
    return np.asarray(Image.fromarray(roi).resize((80,20), Image.Resampling.BILINEAR))[None].copy()


def network(task):
    classes = {'layout':2, 'kie':len(FIELDS)}[task]
    return nn.Sequential(
        nn.Conv2d(1, 8, 3, padding=1), nn.BatchNorm2d(8), nn.ReLU(), nn.MaxPool2d(2),
        nn.Conv2d(8, 16, 3, padding=1), nn.BatchNorm2d(16), nn.ReLU(), nn.MaxPool2d(2),
        nn.Conv2d(16, 24, 3, padding=1), nn.BatchNorm2d(24), nn.ReLU(),
        nn.AdaptiveAvgPool2d((3,8)), nn.Flatten(), nn.Linear(576, classes))
