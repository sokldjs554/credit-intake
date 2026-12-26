"""Guard the window override and escalate unreleasable queue overflow explicitly."""


def conflict(row,i,item):
    b=row['safe'][i]
    page=row['signs'][i+1]
    h=row['h'][i]
    return (item['review'] and item['after']==1 and not item['changed']
            and row['prior78'][i]['split']==0 and b['reason']=='window_start'
            and b['start']<.15 and page['sparse'] and 'primary_conflict' in b['flags']
            and not any(page[k] for k in ('serial','form','signed'))
            and not any(h[k] for k in ('number','strict_number','title'))
            and item['evidence'] in ('none','empty'))


def key(x):
    return x['packet'],x['right']


def assess(row,i,item):
    if item['automatic_registration'] is not False or item['after'] not in (0,1):
        raise ValueError('unsafe input')
    if not 0<=item['risk']<=1 or not 0<=row['safe'][i]['start']<=1:
        raise ValueError('invalid score')
    if item['changed'] and not item['review']:
        raise ValueError('unmarked prior change')
    rollback=conflict(row,i,item)
    tags=set(row['safe'][i]['flags'])
    required=[]
    if rollback:
        required.append('sparse_override')
    if item['changed']:
        required.append('previous_change')
    if item['evidence']=='empty':
        required.append('empty_text')
    if item['risk']>=.50:
        required.append('high_risk')
    if not item['review']:
        required=[]  # only triage alerts raised by the incumbent
    reason='unchanged'
    if item['review']:
        if required:
            reason='+'.join(required)
        elif (item['risk']>=.18 or tags.intersection(
                {'weak_anchor','two_heads_disagree','scan_gap','primary_conflict'})):
            reason='conflict'
        else:
            reason='low_risk'
    return dict(packet=item['packet'],right=item['right'],old=item['after'],
                split=0 if rollback else item['after'],rollback=rollback,
                old_flag=item['review'],old_priority=item['priority'],risk=item['risk'],
                old_rank=item['rank'],reason=reason,mandatory=bool(required),
                automatic_registration=False)


def schedule(batch,items):
    expected={(r['packet'],j+2):(r,j) for r in batch for j in range(len(r['safe']))}
    if (not batch or len({r['packet'] for r in batch})!=len(batch)
            or len({r['group'] for r in batch})!=1 or len(items)!=len(expected)
            or set(map(key,items))!=set(expected)):
        raise ValueError('packet alignment')
    results=[assess(*expected[key(x)],x) for x in items]
    pending=[x for x in results if x['old_flag']]
    if any(type(x['old_rank'])!=int or x['old_rank']<1 for x in pending):
        raise ValueError('invalid ranking')
    ranked=sorted(pending,key=lambda x:(not x['mandatory'],x['reason']=='low_risk',
                                        x['old_rank'],key(x)))
    positions={key(x):j for j,x in enumerate(ranked,1)}
    cap=len(results)//5
    for x in results:
        rank=positions.get(key(x))
        priority=rank is not None and rank<=cap
        flag=x['mandatory'] or priority
        x.update(rank=rank,priority=priority,flag=flag,overflow=flag and not priority,
                 removed=x['old_flag'] and not flag)
    return results
