"""Paired scoring and aggregate-only diagnosis."""
from collections import Counter,defaultdict
from time import perf_counter
import numpy as np
import policy38 as a
import cv2
from stage36 import old,c,interval
from metrics37 import compare,summary,triage,error
from policy37 import priority,inspect_crop

def details(gray,y,raw):
    pp=raw['print']
    features=error(raw['old'],pp,y,gray)
    features['consensus']='agrees_two' if pp.support>=2 else 'no_pair'
    features['prior_relation']='old_correct' if raw['old'].text==y else 'old_same_wrong' if raw['old'].text==pp.text else 'different_wrong'
    features['height_px']='tiny' if gray.shape[0]<16 else 'mid' if gray.shape[0]<32 else 'large'
    features['sharpness_proxy']='low' if np.var(cv2.Laplacian(gray,cv2.CV_32F))<100 else 'other'
    features['score_band']='low' if pp.score<.25 else 'mid' if pp.score<.75 else 'high'
    return features

class Study:
    def __init__(self,models,meta):
        self.model=models
        self.meta=meta
        self.state=defaultdict(list)
        self.minor=defaultdict(Counter)
        self.len_total=Counter()
        self.damage=defaultdict(Counter)
        self.defects=defaultdict(Counter)
        self.chars=0
        self.edits=Counter()
        self.ms=defaultdict(list)
        self.deltas=defaultdict(list)
        self.risk=[]
        self.uncal=[]
        self.print_scores=[]
        self.old_needed=0
        self.calls=Counter()
        self.text_changes=Counter()
        self.page_id=0

    def add(self,gray,y,nets,independent=True):
        # Time an independent fusion run on new samples. Share reads on the old diagnostic data.
        test=independent and len(self.risk)%2==0
        if test:
            t=perf_counter()
            actual=a.standalone(nets,gray,self.model)
            elapsed=1000*(perf_counter()-t)
        raw,times=a.read_all(nets,gray)
        if independent and not test:
            t=perf_counter()
            actual=a.standalone(nets,gray,self.model)
            elapsed=1000*(perf_counter()-t)
        t=perf_counter()
        pair=a.pick(self.model,raw,'pair')[0]
        pair_ms=1000*(perf_counter()-t)
        t=perf_counter()
        chosen,base,risk=a.predict(self.model,raw)
        head_ms=1000*(perf_counter()-t)
        route=a.pool(raw,'fusion')
        calls=sum(v.calls for v in route.values())
        if independent:
            c.require(actual==(chosen,base,risk,calls),'공유 판독과 별도 실행의 후보 불일치')
            self.ms['fusion'].append(elapsed)
        self.ms['fusion_component_sum'].append(sum(times[k] for k in route)+head_ms)
        self.ms['print_stop'].append(times['print'])
        self.ms['hard_stop'].append(times['hard'])
        self.ms['pair_component_sum'].append(times['old']+times['print']+pair_ms)
        self.old_needed+=int('old' in route)
        self.calls[calls]+=1
        self.risk.append(risk)
        self.uncal.append(base)
        self.print_scores.append(priority(raw['print']))
        texts=dict(vote=raw['old'].text,print_stop=raw['print'].text,hard_stop=raw['hard'].text,
                   pair=pair,fusion=chosen)
        c.require(pair in (texts['vote'],texts['print_stop'],'') and
                  chosen in ('',texts['vote'],texts['print_stop'],texts['hard_stop']),'후보 외 문자열')
        self.chars+=len(y)
        for key,txt in texts.items():
            self.state[key].append(old.state(txt,y))
            self.edits[key]+=c.edits(y,txt)
        situation='old_only' if texts['vote']==y!=texts['print_stop'] else 'print_only' if texts['print_stop']==y!=texts['vote'] else 'both_correct' if texts['vote']==texts['print_stop']==y else 'both_missed'
        self.text_changes[situation]+=1
        for name in ('pair','fusion'):
            self.minor[name][situation+'_'+self.state[name][-1]]+=1
        length='2-3' if len(y)<=3 else '4-5' if len(y)<=5 else '6-8'
        self.len_total[length]+=1
        if self.state['print_stop'][-1]=='wrong':
            for key,tag in details(gray,y,raw).items():
                self.defects[key][tag]+=1
                self.damage[key+'/'+tag][self.state['fusion'][-1]]+=1
            for m in ('pair','hard_stop','fusion'):
                self.defects[m][self.state[m][-1]]+=1

    def endpage(self,n):
        if not n:return
        self.page_id+=1
        for key in ('pair','hard_stop','fusion'):
            x=self.state[key][-n:].count('correct')
            y=self.state['print_stop'][-n:].count('correct')
            self.deltas[key].append((n,x-y))

    def report(self):
        n=len(self.risk)
        if not n:return dict(n=0,pages=0,registration=False)
        metrics={}
        for key in a.MODES:
            v=summary(self.state[key])
            c.require(v['n']==n,'경로별 채점 수 불일치')
            metrics[key]=dict(**v,cer=self.edits[key]/self.chars)
        ref=metrics['print_stop']
        c.require(sum(self.text_changes.values())==sum(self.calls.values())==sum(self.len_total.values())==n,'후보 합계 불일치')
        c.require(sum(x for x,_ in self.deltas['fusion'])==n,'페이지 합계 불일치')
        for g in self.defects.values():c.require(sum(g.values())==ref['wrong'],'오류 분류 합계 불일치')
        times={k:dict(n=len(t),p50_ms=float(np.median(t)),p95_ms=float(np.percentile(t,95)),
                      total_ms=sum(t)) for k,t in self.ms.items()}
        v=metrics['fusion']
        trans={k:compare(self.state['print_stop'],self.state[k]) for k in ('pair','hard_stop','fusion')}
        trans['vote_to_print']=compare(self.state['vote'],self.state['print_stop'])
        return dict(n=n,pages=self.page_id,metrics=metrics,transitions_from_print=trans,
                    baseline_partition=self.text_changes,by_partition=dict(self.minor),digit_counts=self.len_total,
                    print_errors=dict(self.defects),fusion_on_errors=dict(self.damage),times=times,
                    accuracy_improved=v['correct']>ref['correct'] and v['wrong']<=ref['wrong'],
                    delta_pp=100*(v['correct']-ref['correct'])/n,
                    paired_page_ci95_pp={k:interval(z) for k,z in self.deltas.items()},
                    risk_before=a.calibration(self.uncal,self.state['fusion']),
                    risk_after=a.calibration(self.risk,self.state['fusion']),
                    review=triage(self.risk,self.state['fusion'],self.meta['threshold']),
                    print_review=triage(self.print_scores,self.state['print_stop'],None)['27.5pct'],
                    old_needed=self.old_needed,fusion_forward_histogram=self.calls,registration=False)
