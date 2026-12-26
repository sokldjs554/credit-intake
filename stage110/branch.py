"""Secondary bank branch stress test only, excluded from primary scores."""
from . import plan
spec=plan.spec

def jobs():
    yield from plan.jobs(branch=True)
