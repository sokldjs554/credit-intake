"""Only re-open disputed scans. Preserve the review block for every change."""
import re
from stage81.policy import clean
from stage82.policy import GUIDE, MERGE

def routes(r):
    pages=r['evidence82']['pages']
    if not r['ocr']:
        return {}
    out={}
    for j,(e,l,h,rel,w) in enumerate(zip(r['stage82'],pages[:-1],pages[1:],r['relation'],r['window'],strict=True)):
        if (not e['review'] or rel in ('first','ordered') or h['guide'] or h['back']
            or e['reason'] in MERGE or e['reason'] in ('listed_body','number_reset')):
            continue
        if e['split']:
            if l['join_title'] and h['continued'] and not h['code']:
                out[str(j+2)]='continuation'
        elif not r['title81'][j+1] and max(w['context'],w['single'])>=.5:
            if l['name'] and l['name'] in {x['title'] for x in r['list81']}:
                out[str(j+2)]='list'
            elif l['code'] and not h['code']:
                out[str(j+2)]='short'
    return out

def classify(route,line):
    s=clean(line)
    if GUIDE.search(s[:34]):
        return ''
    if route=='continuation':
        if re.match(r'^[2-9][.,、)]',line) and re.search('제3자제공|자격요건확인|동의서효력',s[:50]):
            return 'consent_subsection'
    elif route=='short':
        if s in ('위임장','신청서','각서','확약서','서약서','추천서','동의서'):
            return s
    elif route=='list':
        m=re.match(r'^(응시원서|이력서|자기소개서|직무수행계획서|사업계획서|경력증명서)(?:서식|양식|$)',s)
        if m:
            return m[1]
    return ''

def revise(r):
    plan=routes(r)
    if set(r['reread'])!=set(plan):
        raise ValueError('misrouted evidence')
    out=[]
    for j,a in enumerate(r['stage82']):
        key=str(j+2)
        b=dict(a,flags=a['flags'].copy())
        if key in plan:
            mode=plan[key]
            cue=r['reread'][key]
            valid=False
            if mode=='list':
                names=[x['title'] for x in r['list81']]
                first=r['evidence82']['pages'][j]['name']
                valid=bool(cue and classify(mode,cue)==cue and (first,cue) in zip(names,names[1:]))
            elif mode=='short':
                valid=bool(cue and classify(mode,cue)==cue)
            else:
                valid=cue=='consent_subsection'
            if valid:
                reason='crop_'+mode
                b.update(reason=reason,decision=None,review=True,split=int(mode!='continuation'))
                b['flags'].append(reason)
        out.append(b)
    return out
