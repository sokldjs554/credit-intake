"""Estimate small scan skew from long horizontal lines, without field values."""
import numpy as np
from PIL import Image


def straighten(page):
    view = page.convert('L')
    view.thumbnail((760, 1100))
    # Strong rules concentrate many dark pixels on very few rows after correction.
    def quality(angle):
        probe = view.rotate(angle, resample=Image.Resampling.BILINEAR, fillcolor=255)
        dark = (np.asarray(probe) < 178).sum(axis=1) / probe.width
        return float(np.sum(dark**3))

    base = quality(0)
    score, angle = max((quality(step/10), step/10) for step in range(-30, 31) if step)
    if base == 0 or score < 1.25*base:
        return page, 0.
    return page.rotate(angle, resample=Image.Resampling.BICUBIC, fillcolor=255), angle
