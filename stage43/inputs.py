"""Rebuild the ordered 42 splits and append a disjoint continuation, without touching 42."""
from collections import Counter
from contextlib import ExitStack
import json
from pathlib import Path

import run as job
from run import base, c, s, r, b, ex, prev, quality, picker, eng, st

CODE42='9fffeb57a627be469e1aff6e004f45891fb8a5e2ab4e66df2573ee4a4f7f11ff'
SPLIT42='3e5fbdf981a32549979e3a70a04ca2c49414043e57a0c39dbeb6cd854c7b575d'
POLICY42='046f53e15d2b7d8aa8be19078e6a25ce53d11f1ded2a70d01253fd6407630a0d'


def next_group(labels, read, groups, stats):
    rows=prev.tail(labels,read,groups,stats)
    if len(rows)==r.FRESH:
        rows+=prev.tail(labels,read,[*groups,rows],stats)
    c.require(len({x[0] for x in rows})==len(rows),'선정 중복')
    return rows


def check_code():
    files=[*job.HERE.glob('*.py'),job.ROOT/'local41/check.py',job.ROOT/'serving/digits41.py',
           job.ROOT/'records/42/protocol.md']
    c.require(job.stable_digest({p.name:base.sha(p) for p in files})==CODE42,'기존 42 코드 확인 필요')


def collect(ref,root,source):
    print('632 VS1 → VL1 → 71301 은행 신청서 VS → VL · ZIP 4개만 선택하세요.',flush=True)
    pair=picker.choose('632')
    prior=picker.choose('71301')
    with ExitStack() as stack:
        images,rd=c.inventory(pair[0],'image',stack)
        labels,rl=c.inventory(pair[1],'label',stack)
        c.require(images and images.keys()==labels.keys(),'632 입력 쌍 불일치')
        stats=[quality.audit() for _ in range(7)]
        seen=s.prior(prior)
        groups=[s.sample(images,labels,rl,stats[0])]
        groups.append(r.later(labels,rl,groups[0],stats[1]))
        groups.append(b.extra(labels,rl,*groups,stats[2]))
        for i in (3,4):
            groups.append(prev.tail(labels,rl,groups,stats[i]))
        original=dict(quality=dict(invalid_cells=dict(outside_or_empty_polygon=8,
                    dimension_mismatch=1140,multi_frame=4)),balance=dict(targets=2312),
                    counts=dict(selected_pages=250,selected_cells=1160))
        q,_,h=ex.prepare(groups[0],images,rd,stats[0],original)
        queues,sources=[q],[h]
        for i in range(1,5):
            q,h=r.fresh_queue(groups[i],images,rd,stats[i])
            queues.append(q)
            sources.append(h)
        base.check_identity(ref,seen,groups,sources)
        for i in (5,6):
            items=next_group(labels,rl,groups,stats[i])
            q,h=r.fresh_queue(items,images,rd,stats[i])
            groups.append(items)
            queues.append(q)
            spec=dict(input_hash=h,labels=r.signature(items),candidates=len(items),
                      code=CODE42 if i==5 else source)
            if i==5:
                c.require(job.stable_digest(spec)==SPLIT42,'42 표본 지문 불일치')
        spec['prior']=SPLIT42
        repeated=job.lock(root,'selection-43-v1',spec)
        print('43 · 후보',len(items),'장 · 표본 고정 · 재실행',repeated,flush=True)
        batches=[[] for _ in range(7)]
        for i,expected in enumerate(base.expected(ref)):
            def keep(key,part):
                if i or b.fold(key)==0:
                    batches[i].append(part)
            base.collect(queues[i],rd,stats[i],seen,str(36+i),expected,keep)
        c.require(sum(map(len,batches[0]))==1421,'초기 학습 수 변경')
        summary={}
        for i in (5,6):
            cnt=Counter()
            for _,part in b.crops(queues[i],rd,stats[i],seen,cnt,str(37+i)):
                batches[i].append(part)
            balance=b.balance(sum(map(len,batches[i])),cnt,stats[i])
            summary[str(37+i)]=dict(balance=balance,candidates=len(groups[i]),pages=len(batches[i]),
                unscorable=dict(stats[i]['invalid_cells']),unknown_schema=stats[i]['scan']['unknown_schema'])
        c.require(summary['42']['balance']==dict(targets=2245,scored=2228,duplicates=1,unscorable=16)
                  and len(batches[5])==506,'42 재현 분모 오류')
        return batches,dict(groups=summary,repeat_selection=repeated,selection_hash=job.stable_digest(spec))


def check_policy(rule,digests):
    c.require(job.stable_digest(rule)==POLICY42 and rule['selection']==SPLIT42,
              '42 정책 지문 불일치 · 기존 결과를 보존합니다.')
    c.require(digests==rule['networks'],'42 가중치 불일치 · 기존 Windows 환경을 확인하세요.')


def restore(ref,paths,root,batches):
    cnn,vit,fp=job.start_models(paths,ref)
    train=[row for pp in batches[1:3] for page in pp for row in page]
    c.require(len(train)==2380,'추가 학습 분모 오류')
    models,loss=st.train_pair(cnn,vit,train)
    digests=[eng.digest(net.net) for net in models]
    old=root/'policy-42-v1.json'
    if old.is_file():
        rule=json.loads(old.read_bytes())
    else:
        print('기존 정책 파일 없음 · 39·40단계에서 지문 재구성')
        nets=[fp,*models]
        weights=st.fit_ranker(nets,batches[3])
        cut=st.lock_cut(st.get_queue(nets,weights,batches[4]))
        rule=dict(weights=weights,cut=cut,networks=digests,selection=SPLIT42)
    check_policy(rule,digests)
    print('42 · CNN 및 ViT 지문 일치',flush=True)
    return models[0],train,dict(n=len(train),loss=loss,matched_42=True,policy_rebuilt=not old.is_file())
