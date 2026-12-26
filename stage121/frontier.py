"""Measure a budget curve without using the outcomes to pick the operational threshold."""
from itertools import groupby


def sweep(rows):
    results={}
    for percent in (10,20,30,40,50):
        trial=[]
        for _,group in groupby(rows,lambda r:(r['condition'],r['packet'])):
            packet=list(group)
            k=len(packet)*percent//100
            for x in packet:
                y=dict(x)
                y['alert121']=x['rank121']>0 and x['rank121']<=k
                y['removed_protection']=x['locked121'] and not y['alert121']
                trial.append(y)
        results[str(percent)]=dict(alerts=sum(x['alert121'] for x in trial),
            ignored_locked=sum(x['removed_protection'] for x in trial),
            missed=sum(not x['alert121'] and x['decision121']!=x['truth'] for x in trial))
    return results
