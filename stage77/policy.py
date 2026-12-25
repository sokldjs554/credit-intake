"""Context can request review. Only observed titles can alter a proposal."""
import re
from stage75.label import parse
from stage75.policy import serial
from stage76.policy import number


def route(r):
    ids=[number(e,a) for e,a in zip(r['evidence'],r['regions'],strict=True)]
    reason=['']*len(ids)
    for i in range(1,len(ids)-1):
        prev,n,nxt=ids[i-1:i+2]
        e=r['evidence'][i]
        if n or not prev or e['conflict'] or r['regions'][i]['code'] or e['back'] or r['markers'][i]['back']:
            continue
        if nxt==prev+2 and not r['baseline'][i-1]['split']:
            reason[i]='gap'
        elif nxt==prev+1 and r['baseline'][i-1]['split']:
            reason[i]='possible_continuation'
    return reason


def heading(line):
    # Retain only normalized evidence, not OCR text or personal details.
    t=re.sub(r'\s+','',line)
    title=re.sub('[^가-힣]','',t[:30])
    roster=bool(re.match(r'^(?:팀|단체|참여|동아리|회원|인력|조직|구성원|구성인원|소속|임직원|종사자|인원).{0,7}(?:현황|명단|목록)',title))
    own=bool(re.search(r'신청서|동의서|확인서|서약서|계획서|계약서|보고서|확약서|추천서|공고',title))
    return dict(code=parse(t),roster=roster,standalone=own)


def revise(r,*,decide=True,rank=True):
    routes=route(r)
    out=[]
    for i,(b,info) in enumerate(zip(r['baseline'],r['context'][1:],strict=True),1):
        reason=routes[i]
        a=dict(b,flags=b['flags'].copy())
        if reason:
            e=r['evidence'][i]
            left=r['evidence'][i-1]
            expected=number(left,r['regions'][i-1])+1
            veto=(e['reference'] or e['conflict'] or r['signals74'][i]['chapter']
                  or r['markers'][i]['subform'] or r['topics'][i]['budget'])
            a['flags'].append(reason)
            a.update(decision=None,review=True,reason='verify_sequence')
            if decide and not veto:
                if reason=='gap' and serial(info['code'])==str(expected) and not info['roster']:
                    a.update(split=1,reason='read_missing_id')
                elif (reason=='possible_continuation' and info['roster'] and info['parent']
                      and not (info['code'] or info['standalone'] or r['topics'][i]['serial'])):
                    a.update(split=0,reason='linked_roster')
            if a['split']!=b['split']:
                a['flags'].append(a['reason'])
            elif rank:
                # An unresolved contradiction outranks ordinary model uncertainty.
                a['priority']=round(1+a['priority'],8)
            if a['split']!=int(r['z'][i-1]>=0) and 'primary_conflict' not in a['flags']:
                a['flags'].append('primary_conflict')
        elif (rank and b['review'] and 'weak_anchor' in b['flags']
              and not number(r['evidence'][i],r['regions'][i])):
            a['priority']=round(a['priority']+.15,8)
        out.append(a)
    return out
