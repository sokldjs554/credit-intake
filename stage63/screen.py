"""Verify page-level visual independence from historical forms."""
import sys
from pathlib import Path
from stage62.screen import finish, run, verify, verify_plan
from audit62b import spec as previous
from audit63 import spec


if __name__ == "__main__":
    *past, a, b, c, d, e, f, g = map(Path, sys.argv[1:])
    history = finish(verify(run(*past), a), b, c, d, e)
    history = verify_plan(history, previous(), f, 1734)
    verify_plan(history, spec(), g, 1803)
