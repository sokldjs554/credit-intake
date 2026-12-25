"""Decide adoption once across conditions. The experiment cannot enable registration."""
from stage80b.plan import VARIANTS

def decide(rows):
    if tuple(x['group'] for x in rows)!=VARIANTS:
        raise ValueError('missing group')
    used=[x for x in rows if x['group']!='repeat']
    for row in used:
        if row['budget']!=row['edges']//5:
            raise ValueError('budget mismatch')
        for suffix in ('before','after'):
            if not 0<=row['silent_'+suffix]<=row['outside_'+suffix]<=row['error']<=row['edges']:
                raise ValueError('invalid risk count')
    def total(k):
        return sum(row[k] for row in used)
    before,after=total('outside_before'),total('outside_after')
    worse=[x['group'] for x in used if x['outside_after']>x['outside_before']]
    adopt=after<before and not worse
    return dict(outside_before=before,outside_after=after,worse='|'.join(worse),
                adopted=adopt,active='80b' if adopt else '80',automatic_registration=False)
