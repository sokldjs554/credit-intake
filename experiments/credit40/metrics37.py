"""Only counters, risk rankings and paired outcomes leave the crop loop."""
from collections import Counter,defaultdict
from time import perf_counter
import numpy as np
import policy37 as pol
import stage36 as s
from stage36 import c

METHODS=('noise','vote','stop','adaptive','print_once','print_stop')
def passes(wrong,passed,hold,n):
    return bool(passed and wrong*100<=passed and hold*200<=55*n)

def summary(states):
    n=len(states)
    a=Counter(states)
    k,w,h=(a[i] for i in ['correct','wrong','hold'])
    c.require(k+w+h==n,'판정 합계 오류')
    return dict(correct=k,wrong=w,hold=h,n=n,risk=w/(k+w) if k+w else None,
                limits_met=passes(w,k+w,h,n),accuracy=k/n if n else None)

def compare(left,right):
    x=Counter(a+'_'+b for a,b in zip(left,right,strict=True))
    return dict(x)

def stage(pred,truth):
    return s.old.state(pred.text,truth)

def decide_review(scores,threshold):
    # No labels are available to this decision. Abstention always wins over acceptance.
    return [t<=0 or threshold is None or t<=threshold for t in scores]

def calibrate(records):
    from my_policy32 import choose,measure
    c.require(len(records)==200,'71301 보정 200칸 필요')
    ts=choose(records,100,55)
    return dict(threshold=ts,feasible=ts is not None,calibration=measure(records,ts))

def triage(scores,states,threshold):
    def at(flags):
        out=['hold' if f else state for f,state in zip(flags,states,strict=True)]
        r=summary(out)
        r['wrong_held']=sum(x=='wrong' and y=='hold' for x,y in zip(states,out))
        r['correct_held']=sum(x=='correct' and y=='hold' for x,y in zip(states,out))
        return r
    # Priority queue at the original review capacity. Never silently accept an invalid read.
    n=len(states)
    order=sorted(range(n),key=lambda k:(scores[k],k))
    result={}
    for name,num in [('10pct',n//10),('27.5pct',55*n//200),('50pct',n//2)]:
        picked=set(order[:num])
        r=at([i in picked or v<=0 for i,v in enumerate(scores)])
        r['over_budget']=r['hold']>num
        result[name]=r
    result['strict']=at(decide_review(scores,threshold))
    # Lower bound on review load with perfect error ranking, without changing predictions.
    a=Counter(states)
    result['oracle_min_hold']=n-min(n,a['correct']+min(a['wrong'],a['correct']//99)) if a['correct'] else None
    return result

def error(a,b,y,gray):
    kind=pol.inspect_crop(gray)[1]
    if not b.text:edit='empty'
    elif len(b.text)<len(y):edit='shorter'
    elif len(b.text)>len(y):edit='longer'
    else:edit='same_length_different_digit'
    return dict(pattern=edit,agreement='unanimous' if len(set(b.views))==1 else
                'two' if b.support>=2 else 'no_majority',view='same_output' if a.text==b.text else 'changed_output',
                image=kind,length='2-3' if len(y)<=3 else '4-5' if len(y)<=5 else '6-8',
                distance='one' if c.edits(y,b.text)==1 else 'multiple')

class Bench:
    def __init__(self,net,threshold,trained):
        self.trained=trained
        self.extra=[]
        self.net=net
        self.threshold=threshold
        self.states=defaultdict(list)
        self.timings=defaultdict(list)
        self.calls=defaultdict(Counter)
        self.edits=Counter()
        self.chars=0
        self.scores=[]
        self.diagnostics=defaultdict(Counter)
        self.total_conditions=Counter()
        self.reasons=Counter()
        self.page_deltas=[]
        self.routes=defaultdict(Counter)
    def add(self,gray,y):
        batch={}
        # Rotate order across crops. Each path makes its own real forward calls.
        start=len(self.scores)%len(METHODS)
        for k in METHODS[start:]+METHODS[:start]:
            t=perf_counter()
            if k in ('noise','print_once'):
                txt=(self.net if k=='noise' else self.trained).read(gray)[0]
                v=pol.Prediction(txt,0.,1,'raw',1,(txt,))
            elif k=='adaptive':
                v=pol.adaptive(self.net,gray)
            elif k=='print_stop':
                v=pol.exact(self.trained,gray,True)
                risk=pol.priority(v)
            else:v=pol.exact(self.net,gray,k=='stop')
            self.timings[k].append((perf_counter()-t)*1000)
            self.states[k].append(stage(v,y))
            self.edits[k]+=c.edits(y,v.text)
            self.calls[k][v.calls]+=1
            batch[k]=v
        self.chars+=len(y)
        self.scores.append(risk)
        a,b,fast,new,single,trained=(batch[k] for k in METHODS)
        c.require(trained.views[0]==single.text,'인쇄체 경로 첫 판독 불일치')
        c.require(b.text==fast.text and a.text==b.views[0]==new.views[0],'동일 입력 또는 조기 종료 불일치')
        self.reasons[new.reason]+=1
        self.routes[new.reason][stage(b,y)+'_'+stage(new,y)]+=1
        self.total_conditions[pol.inspect_crop(gray)[1]]+=1
        if stage(a,y)==stage(b,y)=='wrong':
            for k,v in error(a,b,y,gray).items():self.diagnostics[k][v]+=1
            self.diagnostics['adaptive'][stage(new,y)]+=1
            self.diagnostics['print_stop'][stage(trained,y)]+=1
        return dict(noise=(a.text,self.timings['noise'][-1]),pad=(b.views[1],0.),vote=(b.text,self.timings['vote'][-1]))
    def endpage(self,n):
        if n:
            v=self.states['vote'][-n:].count('correct')
            a=self.states['adaptive'][-n:].count('correct')
            self.page_deltas.append((n,a-v))
            self.extra.append((n,self.states['print_stop'][-n:].count('correct')-v))
    def report(self):
        n=len(self.scores)
        c.require(n and n==sum(r[0] for r in self.page_deltas),'유효 표본 또는 페이지 집계 확인 필요')
        metrics={}
        for k in METHODS:
            r=summary(self.states[k])
            q=self.calls[k]
            times=self.timings[k]
            c.require(r['n']==sum(q.values())==len(times)==n,'경로별 건수 불일치')
            r.update(cer=self.edits[k]/self.chars,calls=dict(q),forward_count=sum(i*j for i,j in q.items()),
                     reread=1-q[1]/n,third_or_more=1-(q[1]+q[2])/n,
                     total_ms=sum(times),p50_ms=float(np.median(times)),p95_ms=float(np.percentile(times,95)))
            metrics[k]=r
        transitions={a+'_to_'+b:compare(self.states[a],self.states[b]) for a,b in
                     [('noise','vote'),('vote','adaptive'),('noise','adaptive'),('vote','print_stop'),('print_once','print_stop')]}
        both=transitions['noise_to_vote'].get('wrong_wrong',0)
        c.require(both==sum(self.diagnostics['adaptive'].values()) and
                  all(sum(t.values())==both for t in self.diagnostics.values()),'오류 분류 합계 불일치')
        a,v,e=(metrics[k] for k in ('adaptive','vote','stop'))
        t=metrics['print_stop']
        return dict(n=n,pages=len(self.page_deltas),metrics=metrics,transitions=transitions,
                    stop_matches_all=True,stop_faster=e['total_ms']<v['total_ms'] and e['p50_ms']<v['p50_ms'],
                    adaptive_correct_gain=a['correct']-v['correct'],adaptive_wrong_change=a['wrong']-v['wrong'],
                    adaptive_improves=a['correct']>v['correct'] and a['wrong']<=v['wrong'] and
                        a['total_ms']<v['total_ms'] and a['p50_ms']<v['p50_ms'],
                    paired_adaptive_minus_vote_pp=s.interval(self.page_deltas),
                    print_stop_improves=t['correct']>v['correct'] and t['wrong']<=v['wrong'] and
                        t['total_ms']<v['total_ms'] and t['p50_ms']<v['p50_ms'],
                    paired_print_minus_vote_pp=s.interval(self.extra),
                    both_wrong=both,breakdown=dict(self.diagnostics),conditions=self.total_conditions,
                    adaptive_paths=self.routes,review_method='print_stop',review=triage(self.scores,self.states['print_stop'],self.threshold),
                    registration=False)
