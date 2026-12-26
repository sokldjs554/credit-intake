"""Post-freeze sensitivity to batch size. Re-run ranks, never adjust the policy."""
import json
import csv
from .audit import SPECS,R,read,paths
from .policy import schedule
from .inspect_pdf import preserve_single
from stage100.ranker import load
from stage100.policy import route
from stage95.risk import load as old
from stage105.policy import policy


def run():
    models=load(),old()
    output={}
    for name in SPECS:
        d=R/name
        trace,baseline,now=map(read,paths(name,d))
        with (d/'boundaries.csv').open(encoding='utf-8-sig') as f:
            truth={(x['condition'],int(x['packet']),int(x['right'])):int(x['truth'])
                   for x in csv.DictReader(f)}
        solo=[]
        for a,b in zip(baseline,now,strict=True):
            group=[row for row in trace if row['group']==a['group']]
            pooled=policy(route(group,*models),group)
            if pooled!=a['rows'] or schedule(group,pooled)!=b['rows']:
                raise ValueError('batch decision drift')
            for item in group:
                single=[item]
                results=schedule(single,policy(route(single,*models),single))
                for x in results:
                    t=truth.pop((a['group'],x['packet'],x['right']))
                    solo.append(dict(**x,wrong=x['split']!=t,previous_wrong=x['old']!=t))
        if truth:
            raise ValueError('incomplete')
        protected=preserve_single(solo)
        output[name]=dict(protected_alerts=sum(x['flag'] for x in protected),
            protected_silent=sum(x['wrong'] and not x['flag'] for x in protected),edges=len(solo),alerts=sum(x['flag'] for x in solo),
            alerts_before=sum(x['old_flag'] for x in solo),errors=sum(x['wrong'] for x in solo),
            overflow=sum(x['overflow'] for x in solo),
            silent_before=sum(x['previous_wrong'] and not x['old_flag'] for x in solo),
            silent=sum(x['wrong'] and not x['flag'] for x in solo))
    return output

if __name__=='__main__':
    print(json.dumps(run(),indent=2))
