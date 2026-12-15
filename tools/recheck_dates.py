"""Replay the submitted date checks and compare two calendar conventions."""
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from extract import application_amount, company_pair
from rules import intake_dates as user
from tools.check_intake_dates import check_dates, packets, STAMP

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT/'records/17'


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def replay():
    report = json.loads((DIR/'submission.json').read_text())
    deps = {'company': digest(company_pair.__file__), 'amount': digest(application_amount.__file__)}
    for name, stage in [('company', 16), ('amount', 14)]:
        prev = json.loads((ROOT/f'records/{stage}/submission.json').read_text())
        assert deps[name] == prev['source_sha256']
    inputs = ROOT/'records/16/pairs.json'
    assert digest(inputs) == json.loads((inputs.parent/'submission.json').read_text())['inputs_sha256']
    pairs = {p['key']: {k:v for k,v in p.items() if k != 'expected_match'}
             for p in json.loads(inputs.read_text())['cases'] if p['key'] in ['P01', 'P04']}
    rebuilt = dict(stage='intake-dates-v1', synthetic=True, source_sha256=digest(user.__file__),
                   dependencies=deps, tests=check_dates(vars(user)), received_at=STAMP.isoformat(),
                   seoul_day=user.seoul_day(STAMP).isoformat(),
                   rows=packets(vars(user), vars(company_pair), vars(application_amount), pairs))
    assert rebuilt == report
    return rebuilt


def design():
    # Label each transition in calendar terms, without consulting the tested implementation.
    boundaries = [('2024-02-28','2024-02-29'), ('2024-02-29','2024-03-01'),
                  ('2026-12-31','2027-01-01'), ('2100-02-28','2100-03-01')]
    for num, (prev, day) in enumerate(boundaries, 1):
        change = datetime.fromisoformat(prev+'T15:00:00+00:00')
        old = (date.fromisoformat(prev)-timedelta(days=30)).isoformat()
        after = (date.fromisoformat(day)+timedelta(days=5)).isoformat()
        common = dict(applied=old, closed=old, issued=old, expires=after, start=old, end=old)
        cases = [
            ('만료', dict(expires=prev), [], ['tax']),
            ('발급', dict(issued=day), ['tax'], []),
            ('신청', dict(applied=day), ['application'], []),
            ('결산', dict(closed=day), ['financial'], []),
            ('거래 종료', dict(end=day), ['account'], []),
            ('동시 위반', dict(issued=day, end=day, applied=day, closed=day),
             ['application','financial','tax','account'], []),
            ('유효', {}, [], []),
            ('결측과 역전', dict(closed=None, start=after), ['financial','account'], ['financial','account']),
        ]
        for idx, (label, update, before, at) in enumerate(cases, 1):
            for phase, delta, expected_day, expected in [
                ('before', -1, prev, before), ('at', 0, day, at), ('later', 32400, day, at)
            ]:
                stamp = change + timedelta(seconds=delta)
                yield dict(group=f'B{num}-{idx}', case=label, phase=phase,
                           received_at=stamp.isoformat(), fields={**common, **update},
                           expected_day=expected_day, expected=expected)


def evaluate():
    original = replay()
    rows = []
    for item in design():
        stamp = datetime.fromisoformat(item['received_at'])
        f = item['fields']
        # Use the same rules with the comparison day forced to the UTC calendar date.
        utc_clock = datetime.combine(stamp.date(), datetime.min.time(), timezone.utc)
        baseline = user.date_issues(f, utc_clock)
        result = user.date_issues(f, stamp)
        seoul = user.seoul_day(stamp).isoformat()
        for minutes in (-480, 330, 840):
            other = stamp.astimezone(timezone(timedelta(minutes=minutes)))
            assert user.seoul_day(other).isoformat() == seoul
            assert user.date_issues(f, other) == result
        rows.append(dict(**item, utc=baseline, seoul=result, seoul_day=seoul))

    def stats(key):
        return dict(false_pass=sum(bool(r['expected']) and not r[key] for r in rows),
                    false_hold=sum(not r['expected'] and bool(r[key]) for r in rows),
                    exact=sum(r[key] == r['expected'] for r in rows))
    return dict(synthetic=True, submission_sha256=digest(DIR/'submission.json'),
                tests=original['tests'], scenarios=len(original['rows']),
                satisfied=sum(not r['issues'] for r in original['rows']),
                variants=len(rows), groups=len({r['group'] for r in rows}),
                wrong_dates=sum(r['seoul_day'] != r['expected_day'] for r in rows),
                utc=stats('utc'), seoul=stats('seoul'), rows=rows)


if __name__ == '__main__':
    data = evaluate()
    text = json.dumps(data, indent=2, ensure_ascii=False)+'\n'
    path = DIR/'recheck.json'
    if path.exists() and path.read_text() != text:
        raise ValueError('Replay differs from the stored results.')
    path.write_text(text)
    print({k:v for k,v in data.items() if k!='rows'})
