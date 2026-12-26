"""Do not trade away an unresolved old alert. Experimental swaps stay in the queue."""
from stage81.queue import protected
from .policy import evidence,MERGE

def identity(e):
    return e['packet'],e['right']

def risk(r,j):
    p=r['evidence82']['pages']
    a=r['new'][j]
    cue=evidence(p[j],p[j+1],r['evidence82']['order'])
    if cue in MERGE and not a['split'] or cue=='listed_body' and a['split']:
        return 'explained'
    if (cue in ('possible_body','number_reset') and not a['split'] or
            cue in ('possible_instructions','guide_conflict') and a['split']):
        return 'unresolved'
    w=r['window'][j]
    scores=[w['single'],w['context']]
    if (a['split'] and max(scores)<.35) or (not a['split'] and min(scores)>.65):
        return 'opposed'
    if min(scores)<.35 and max(scores)>.65:
        return 'disagreement'
    return 'keep'

def exchange(batch):
    q=protected(batch)
    cap=q['capacity']
    alarms=q['review_now']+q['waiting']
    by_id={(r['packet'],j+2): risk(r,j) for r in batch for j in range(len(r['new']))}
    # One slot at most. A displaced item remains blocked with its original reason.
    if cap>=5:
        release=next((i for i in reversed(range(len(q['review_now'])))
                      if by_id[identity(alarms[i])]=='explained'),None)
        urgent=next((i for i in range(cap,len(alarms))
                     if by_id[identity(alarms[i])] in ('opposed','unresolved','disagreement')),None)
        if release is not None and urgent is not None:
            alarms[release],alarms[urgent]=alarms[urgent],alarms[release]
    rows=[dict(e,rank=i,original_rank=e['rank'],cue=by_id[identity(e)],
               protected=e['protected'] and i==e['rank'],
               status='review_now' if i<=cap else 'waiting') for i,e in enumerate(alarms,1)]
    return dict(q,review_now=rows[:cap],waiting=rows[cap:])

if __name__=='__main__':
    import sys,json
    from .plan import R
    with (R/'output.jsonl').open() as f:
        batch=[r for r in map(json.loads,f) if r['group']==sys.argv[1]]
    print(json.dumps(exchange(batch) if '--trial' in sys.argv else protected(batch),indent=2))
