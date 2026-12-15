"""Small deterministic fixtures for user-authored pytest cases. No external I/O."""
from rules import registration
from tools.check_registration import exercise, freeze


def run_case(name):
    if name not in ('lost','mismatch','stale'):
        raise ValueError(name)
    fields = dict(holder='가상나무',requested_krw='32000000',applied='2026-12-15',
                  closed='2025-12-31',expires='2026-12-15',end='2026-12-15')
    payload = freeze('F01', fields)
    review = dict(packet_id='F01',revision=2 if name=='stale' else 1,state='ready',issues=[])
    return exercise(vars(registration),review,payload,name)
