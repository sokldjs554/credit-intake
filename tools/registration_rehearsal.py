"""Synthetic-only loopback workload. No configurable host, endpoint or input payload."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import math
from pathlib import Path
import sqlite3
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from rules.registration import same_receipt
from serving.registration_http import initialize
from tools.recheck_registration import freeze, verified_inputs, ROOT
from tools.registration_trial import Receiver, changed


def require(condition, label):
    if not condition:
        raise RuntimeError(label)


def percentile95(values):
    return sorted(values)[math.ceil(len(values)*.95)-1]


def trial(size, workers):
    require(size >= 2 and size % 2 == 0, 'even case count required')
    seed = freeze('F01', verified_inputs()['fields'])
    bodies = [changed(seed, case_id=f'fake-{i}', submission_ref=f'SIM-{i}',
                      requested_krw=str(1000000+100*i),
                      source_document_ids=[f'SIM-{i}-{n}' for n in range(5)]) for i in range(size)]
    keys = [f'sim-key-{i}' for i in range(size)]
    stages = {}
    with TemporaryDirectory() as folder, ThreadPoolExecutor(max_workers=workers) as pool:
        server = Receiver(folder, bodies[0])
        for payload in bodies:
            initialize(server.db, payload)

        def batch(label, method, indices, expected, change=False, reuse_key=False):
            def send(i):
                payload = changed(bodies[i], requested_krw='1') if change else bodies[i]
                start = perf_counter_ns()
                code, receipt = server.call(method, payload, keys[0 if reuse_key else i])
                elapsed = (perf_counter_ns()-start)/1e6
                require(code == expected, f'{label} status {code}')
                if code in (200, 201):
                    require(same_receipt(bodies[i], receipt), 'receipt mismatch')
                return receipt, round(elapsed, 4)
            values = list(pool.map(send, indices))
            latency = [v[1] for v in values]
            stages[label] = dict(method=method, status=expected, count=len(values),
                                 rows=server.count(), median_ms=median(latency),
                                 p95_ms=percentile95(latency), samples_ms=latency)
            return [v[0] for v in values]

        first, second = range(size//2), range(size//2, size)
        try:
            server.start('none')
            initial = batch('normal', 'POST', first, 201)
            batch('key_collision', 'POST', second, 409, reuse_key=True)
            batch('modified_amount', 'POST', second, 409, change=True)
            require(server.count() == size//2, 'rejected request written')
            server.start('drop')
            batch('lost_after_commit', 'POST', second, 0)
            require(server.count() == size, 'commit count after disconnect')
            server.start('none')
            found = batch('lookup_after_restart', 'GET', range(size), 200)
            require(found[:size//2] == initial, 'restart changed receipt')
            replay = batch('duplicate_after_restart', 'POST', list(range(size))*2, 200)
            require(replay == found*2, 'duplicate changed receipt')
            unique = len({r['registration_id'] for r in found})
            with closing(sqlite3.connect(server.db)) as db:
                rows = db.execute('SELECT ref,token,digest,receipt FROM registrations').fetchall()
            observed = {ref: (key, digest, json.loads(rec)) for ref, key, digest, rec in rows}
            expected = {b['submission_ref']: (k, b['payload_sha256'], r)
                        for b, k, r in zip(bodies, keys, found, strict=True)}
            require(len(rows) == unique == size and observed == expected, 'database mismatch')
            return dict(stages=stages, rows=len(rows), distinct_receipts=unique,
                        verified_snapshots=len(observed))
        finally:
            server.stop()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    params = parser.parse_args()
    plan = json.loads((ROOT/'records/26/plan.json').read_text())['local_http']
    runs = [trial(plan['cases'], plan['workers']) for _ in range(plan['runs'])]
    summary = {}
    for label in runs[0]['stages']:
        values = [ms for run in runs for ms in run['stages'][label]['samples_ms']]
        summary[label] = dict(requests=len(values), median_ms=round(median(values), 3),
                              p95_ms=round(percentile95(values), 3))
    report = dict(mode='loopback_synthetic_only', plan=plan, summary=summary, trials=runs)
    params.output.write_text(json.dumps(report, indent=2)+'\n')
    print(summary)
