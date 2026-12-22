"""All exports are counts, numeric metrics and fingerprints. No recognized strings."""
from collections import Counter,defaultdict
from time import perf_counter
import numpy as np
import policy39 as p
from stage36 import old,c,interval
from metrics37 import summary,triage,compare
from policy38 import calibration

def align(y,text):
    # Levenshtein. Break ties diagonal, deletion, insertion. Index 10 = gap.
    m,n=len(y),len(text)
    d=[list(range(n+1))]+[[i]+[0]*n for i in range(1,m+1)]
    for i in range(1,m+1):
        for j in range(1,n+1):
            d[i][j]=min(d[i-1][j-1]+int(y[i-1]!=text[j-1]),d[i-1][j]+1,d[i][j-1]+1)
    i,j=m,n
    while i or j:
        if i and j and d[i][j]==d[i-1][j-1]+int(y[i-1]!=text[j-1]):
            i-=1
            j-=1
            yield int(y[i]),int(text[j])
        elif i and d[i][j]==d[i-1][j]+1:
            i-=1
            yield int(y[i]),10
        else:
            j-=1
            yield 10,int(text[j])

class Study:
    def __init__(self,net,model,rules):
        self.net,self.model,self.rules=net,model,rules
        self.status=defaultdict(list)
        self.times=defaultdict(list)
        self.conf=defaultdict(list)
        self.scaled=defaultdict(list)
        self.matrix={k:np.zeros((11,11),dtype=np.int64) for k in p.MODES}
        self.lengths=defaultdict(lambda:defaultdict(Counter))
        self.calls=defaultdict(Counter)
        self.edits=Counter()
        self.extra=self.chars=self.pages=self.n=0
        self.deltas=defaultdict(list)
        self.diffs=Counter()
    def cell(self,x,y):
        i=self.n%3
        outcomes={}
        for k in p.MODES[i:]+p.MODES[:i]:
            t=perf_counter()
            v=p.read(k,self.net,x,self.model)
            value=p.calibrated(self.rules[k]['scale'],v) if k in self.rules else None
            self.times[k].append(1000*(perf_counter()-t))
            self.calls[k][v.calls]+=1
            self.extra+=int(v.extra)
            outcomes[k]=v
            state=old.state(v.text,y)
            self.status[k].append(state)
            self.lengths[k][len(y)][state]+=1
            if value is not None:
                self.conf[k].append(v.q if v.text else -1.)
                self.scaled[k].append(value)
            self.edits[k]+=c.edits(y,v.text)
            for a,b in align(y,v.text):self.matrix[k][a,b]+=1
        self.chars+=len(y)
        self.n+=1
        base,ft,z=[outcomes[k] for k in p.MODES]
        c.require(z.extra==p.route(base) and z.text in (base.text,ft.text,''),'독립 판독 경로 불일치')
        if not z.extra:c.require(z==base,'재판독 없는 결과 변경')
        self.diffs['changed' if z.text!=base.text else 'same']+=1
    def page(self,part):
        n=len(part)
        if not n:return
        for x,y in part:self.cell(x,y)
        self.pages+=1
        for k in ('tuned','selective'):
            self.deltas[k].append((n,self.status[k][-n:].count('correct')-self.status['pair'][-n:].count('correct')))
    def report(self):
        if not self.n:return dict(n=0,pages=0,registration=False)
        report=dict(n=self.n,pages=self.pages,metrics={},changes={},by_length=dict(self.lengths),
                    rerouted=self.extra,outputs=self.diffs,registration=False)
        for k in p.MODES:
            v=summary(self.status[k])
            t=self.times[k]
            mat=self.matrix[k]
            c.require(len(t)==self.n==v['n'] and int(mat[:10].sum())==self.chars,'분모 불일치')
            c.require(int(mat.sum()-mat.trace())==self.edits[k],'CER 검산 오류')
            top=sorted([(int(mat[i,j]),i,j) for i in range(10) for j in range(10)
                        if i!=j and mat[i,j]],reverse=True)[:5]
            v.update(cer=self.edits[k]/self.chars,p50=float(np.median(t)),p95=float(np.percentile(t,95)),
                     seconds=sum(t)/1000,calls=self.calls[k],confusion=mat.tolist(),top=top,
                     deleted=int(mat[:,10].sum()),inserted=int(mat[10].sum()))
            if k in self.rules:
                v.update(before=calibration(self.conf[k],self.status[k]),
                         after=calibration(self.scaled[k],self.status[k]),
                         review=triage(self.scaled[k],self.status[k],self.rules[k]['threshold']))
            if k!='pair':
                ref=report['metrics']['pair']
                gain=v['correct']-ref['correct']
                report['changes'][k]=dict(counts=compare(self.status['pair'],self.status[k]),
                    delta_pp=100*gain/self.n,ci95_pp=interval(self.deltas[k]),
                    improved=gain>0 and v['wrong']<=ref['wrong'])
            report['metrics'][k]=v
        return report

def show(title,z):
    print(title,z['pages'],'장',z['n'],'칸',z['balance'],flush=True)
    if not z['n']:
        print('신규 평가 미검증 · 미사용 채점 가능 자료 없음')
        return
    for k,v in z['metrics'].items():
        print(k,'정답',v['correct'],'오기입',v['wrong'],'보류',v['hold'],'CER',format(v['cer'],'.2%'),
              'p50/p95 ms',round(v['p50'],3),round(v['p95'],3),'합계 초',round(v['seconds'],3))
        print('빈도·정답 숫자·예측 숫자',v['top'],'누락',v['deleted'],'삽입',v['inserted'])
        if 'review' in v:
            print(k,'Brier 전후',*[round(v[a]['brier'],5) for a in ('before','after')],
                  'ECE 전후',*[round(v[a]['ece'],5) for a in ('before','after')])
            for rule in ('27.5pct','strict'):print(k,rule,v['review'][rule])
            print('이론상 최소 보류',v['review']['oracle_min_hold'])
        if k!='pair':print('pair 대비',z['changes'][k])
    print('재판독',z['rerouted'],'칸 · 최악 조건 개선',z['worst_case'],'· 자동 등록 없음')
