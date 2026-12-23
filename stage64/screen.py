"""Run the historical page similarity screen before replaying 64."""
from pathlib import Path
import sys
from stage63.screen import finish, run, verify, verify_plan, previous, spec as old
from audit64 import spec

if __name__ == '__main__':
    *past, a, b, c, d, e, f, g, h = map(Path, sys.argv[1:])
    history = finish(verify(run(*past), a), b, c, d, e)
    history = verify_plan(history, previous(), f, 1734)
    history = verify_plan(history, old(), g, 1803)
    verify_plan(history, spec(), h, 1875)
