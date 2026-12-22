"""Extra check for synthetic six-digit identifiers. Never repairs OCR or clears a hold."""
import re
from collections import Counter

ROLES = (0, 1, 2, 4)
ID = re.compile('[0-9]{6}')


def line_reason(row, page):
    if (type(row.get('page')) is not int or row['page'] != page
            or row.get('id') != f'{page}-1' or row.get('revision') != 1):
        return 'source'
    if ''.join(str(row.get('label', '')).split()) != '기업번호':
        return 'label'
    value = row.get('value')
    if not isinstance(value, str) or not ID.fullmatch(value):
        return 'format'
    if row.get('runs') != 6 or row.get('digit_views') != [value, value]:
        return 'base'
    e = row.get('crosscheck') or {}
    if not isinstance(e, dict) or e.get('status') != 'agree' or e.get('previous') != value:
        return 'crosscheck'
    views = e.get('views')
    if (e.get('candidate') != value or not isinstance(views, list)
            or len(views) not in (2, 3) or views.count(value) < 2):
        return 'cnn'
    return 'ok'


def inspect(result):
    """Read observations only. No expected labels, sample keys or case-specific branches."""
    decision = result['adapted']
    docs = result['docs']
    reason = []
    trace = []
    numbers = []
    kept = Counter()
    quarantine = result.get('quarantine')
    excluded = quarantine.get('page') if quarantine else None
    if decision['state'] != 'ready' or decision['issues']:
        reason.append('prior_hold')
    if (decision.get('packet_id') != result['sha256'][:16] or
            type(decision.get('revision')) is not int or
            decision['revision'] != (2 if quarantine else 1)):
        reason.append('stale')
    if quarantine and (type(excluded) is not int or not str(quarantine.get('reason') or '').strip()):
        reason.append('quarantine')
    first = 1
    removed = 0
    for doc in docs:
        span = doc['range']
        page, last = span['first'], span['last']
        if type(page) is not int or type(last) is not int or page != first or last < page:
            reason.append('coverage')
            continue
        first = last + 1
        kind = doc['adapted']['joint']
        if type(kind) is not int or doc.get('id') != f"{result['sha256'][:16]}-{page}-{last}":
            reason.append('document')
            continue
        if page == excluded and quarantine:
            removed += 1
            if kind != 0:
                reason.append('quarantine')
            continue
        kept[kind] += 1
        rows = [r for r in doc['rows'] if r.get('slot') == '기업번호']
        if kind not in ROLES:
            if rows:
                reason.append('unexpected_number')
            continue
        status = 'count' if len(rows) != 1 else line_reason(rows[0], page)
        trace.append(dict(kind=kind, page=page, status=status))
        if status == 'ok':
            numbers.append(rows[0]['value'])
        else:
            reason.append(status)
    if first != len(result['split']['raw']) + 1:
        reason.append('coverage')
    if removed != int(bool(quarantine)):
        reason.append('quarantine')
    if kept != Counter(range(5)):
        reason.append('composition')
    if len(numbers) != len(ROLES):
        reason.append('incomplete')
    elif len(set(numbers)) != 1:
        reason.append('conflict')
    elif decision.get('fields', {}).get('number') != numbers[0]:
        reason.append('payload')
    return dict(eligible=not reason, reasons=list(dict.fromkeys(reason)), evidence=trace)


def enforce(result):
    proof = inspect(result)
    if not proof['eligible']:
        d = result['adapted']
        d.update(state='needs_review', fields={})
        for problem in proof['reasons']:
            tag = 'packet44:' + problem
            if problem != 'prior_hold' and tag not in d['issues']:
                d['issues'].append(tag)
    return proof
