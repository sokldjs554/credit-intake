"""Review-only text-layer helper. Raw title text stays in memory."""
from collections import Counter
from difflib import SequenceMatcher
import re
import unicodedata


def normalize(s):
    return re.sub('[^가-힣a-z0-9]','',unicodedata.normalize('NFKC',s).casefold())

def evidence(page):
    lines=[]
    counts=Counter()
    for block in page.get_text('dict',flags=0)['blocks']:
        for line in block.get('lines',[]):
            pieces=[s for s in line['spans'] if normalize(s['text'])]
            if not pieces:
                continue
            for s in pieces:
                counts[round(s['size'])]+=len(normalize(s['text']))
            if line['bbox'][1]/page.rect.height<.24:
                lines.append((max(s['size'] for s in pieces),normalize(''.join(s['text'] for s in pieces))))
    if sum(counts.values())<25:
        return False,None
    if not lines:
        return True,None
    biggest=max(x[0] for x in lines)
    heading=''.join(t for size,t in lines if size>=biggest*.92)
    if len(heading)<4:
        return True,None
    body=counts.most_common(1)[0][0]
    is_title=biggest>=13 and (biggest>=body*1.35 or biggest>=15)
    semantic=biggest>=11 and re.search('약관|설명서|계약서|동의서|신청서',heading)
    return True,heading if is_title or semantic else None

def combine(signals,visual):
    if len(signals)!=len(visual)+1:
        raise ValueError('length')
    last=signals[0][1]
    votes=[]
    reasons=[]
    for (usable,heading),v in zip(signals[1:],visual,strict=True):
        if not usable:
            votes.append(v)
            reasons.append('image_fallback')
            if v:
                last=None
        elif not heading:
            votes.append(0)
            reasons.append('body')
        elif last and SequenceMatcher(None,last,heading,autojunk=False).ratio()>=.92:
            votes.append(0)
            reasons.append('same_heading')
        else:
            votes.append(1)
            reasons.append('new_heading')
            last=heading
    return votes,reasons
