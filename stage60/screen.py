from stage59.data import screen, run, verify, packet, render, signature, np
from audit60 import spec
from audit59 import validate
from pathlib import Path
import sys


def check(h, cache):
    if len(h) != 1448:
        raise ValueError("incomplete history")
    s = spec()
    validate(s)
    for g in s["packets"]:
        pages = render(packet(s, g, cache))
        for k in g:
            d = s["docs"][k]
            x = np.stack([signature(im) for im in pages[: d["pages"]]])
            pages = pages[d["pages"] :]
            score = float((x @ h.T).max())
            if not score < 0.94 or abs(score - d["max_prior"]) > 1e-5:
                raise ValueError(k)
            h = np.vstack([h, x])
    print("checked", len(h))


if __name__ == "__main__":
    *past, old58, old59, new = map(Path, sys.argv[1:])
    check(screen(verify(run(*past), old58), old59), new)
