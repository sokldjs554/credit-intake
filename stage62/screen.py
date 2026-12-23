"""Recheck archived images through the same filtering chain."""

from pathlib import Path
import sys
from stage61.screen import run, verify, screen, verify_plan, dev
from audit61 import spec as prior
from audit62 import spec


def finish(h, old59, old60, old61, new):
    h = screen(h, old59)
    h = verify_plan(h, dev(), old60, 1448)
    h = verify_plan(h, prior(), old61, 1512)
    return verify_plan(h, spec(), new, 1627)


if __name__ == "__main__":
    *past, a, b, c, d, e, f = map(Path, sys.argv[1:])
    from audit62b import spec as second

    history = finish(verify(run(*past), a), b, c, d, e)
    verify_plan(history, second(), f, 1734)
