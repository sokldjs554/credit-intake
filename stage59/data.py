"""Only allow identical sides in the same explicitly paired customer/office copy."""

from stage58.data import assemble, sha, render, verify, signature, np
from audit59 import spec
from stage57.screen import run
from pathlib import Path
import sys


def packet(s, g, cache):
    pdf = assemble(s, g, cache)
    if [sha(im.tobytes()) for im in render(pdf)] != [
        p for k in g for p in s["docs"][k]["pixels"]
    ]:
        raise ValueError("render changed")
    return pdf


def screen(history, cache):
    from audit59 import validate

    s = spec()
    validate(s)
    if len(history) != 1364:
        raise ValueError("incomplete history")
    for g in s["packets"]:
        pages = render(packet(s, g, cache))
        for k in g:
            d = s["docs"][k]
            x = np.stack([signature(im) for im in pages[: d["pages"]]])
            pages = pages[d["pages"] :]
            score = float((x @ history.T).max())
            if not score < 0.94 or abs(score - d["max_prior"]) > 1e-5:
                raise ValueError(k)
            history = np.vstack([history, x])
    print("checked", len(history))
    return history


if __name__ == "__main__":
    *past, old, new = map(Path, sys.argv[1:])
    screen(verify(run(*past), old), new)
