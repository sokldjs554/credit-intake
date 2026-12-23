"""Post-hoc uncertainty: resample the same issuers for both methods, never individual pages."""
import csv
import random
from collections import defaultdict
from pathlib import Path
from .plan import R
from audit58 import table


def compare(folder=R):
    with (folder/'documents.csv').open(encoding='utf8') as f:
        data=list(csv.DictReader(f))
    out=[]
    for group in ('original','reordered','jpeg'):
        for target in ('all','multi','application_multi'):
            pairs=defaultdict(list)
            for d in data:
                if d['group']!=group or (target=='multi' and d['category']=='single'):
                    continue
                if target=='application_multi' and d['category']!=target:
                    continue
                pairs[d['issuer']].append(int(d['candidate'])-int(d['prior']))
            units=[(sum(diff),len(diff)) for diff in pairs.values()]
            def delta(sample):
                return round(100*sum(x for x,_ in sample)/sum(n for _,n in sample),3)
            rng=random.Random(660)
            samples=sorted(delta(rng.choices(units,k=len(units))) for _ in range(10000))
            out.append(dict(group=group,subset=target,issuers=len(units),
                            gain_pp=delta(units),lower_pp=samples[249],upper_pp=samples[9749],
                            improved=sum(x>0 for x,_ in units),worse=sum(x<0 for x,_ in units)))
    return table(out)


if __name__=='__main__':
    print(compare(),end='')
