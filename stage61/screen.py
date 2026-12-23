"""Rebuild and verify page signatures, including the frozen 60 and 61 plans."""

from stage60.screen import screen, run, verify, packet, render, signature, np
from audit61 import spec, dev
from pathlib import Path
import sys


def verify_plan(history, s, folder, expected):
    if len(history) != expected:
        raise ValueError("incomplete history")
    for g in s["packets"]:
        images = render(packet(s, g, folder))
        for key in g:
            d = s["docs"][key]
            x = np.stack([signature(image) for image in images[: d["pages"]]])
            images = images[d["pages"] :]
            largest = float((x @ history.T).max())
            if not largest < 0.94 or abs(largest - d["max_prior"]) > 1e-5:
                raise ValueError(key)
            history = np.vstack([history, x])
    print("checked", len(history))
    return history


if __name__ == "__main__":
    *past, a, b, c, d = map(Path, sys.argv[1:])
    h = screen(verify(run(*past), a), b)
    verify_plan(verify_plan(h, dev(), c, 1448), spec(), d, 1512)
