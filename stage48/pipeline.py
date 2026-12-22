"""Report-specific, review-only intake. No manifest, filename or gold input."""
import io
import os
import re
import subprocess
from time import perf_counter

import fitz
from PIL import Image, ImageOps
from stage47.headers import evidence, combine

DATES = re.compile(r'\b(?:January|February|March|April|May|June|July|August|September|October|November|December) +\d{1,2}, +\d{4}\b')
FIELDS = {'h41': ('reserve_bank_credit','securities_held_outright','treasuries'),
          'g19': ('outstanding','revolving','nonrevolving')}

def header(text):
    head = ' '.join(text.split())[:410]
    match = DATES.search(head)
    if not match:
        return None
    if head.startswith('G.19') and 'Consumer Credit' in head:
        kind = 'g19'
    elif head.startswith('FEDERAL RESERVE statistical release'):
        kind = 'h41' if 'H.4.1' in head else 'notice'
    else:
        return None
    return kind, match.group()

def split(headers):
    # A same-date notice can precede the main release. Never merge on type alone.
    starts = [0]
    for i, item in enumerate(headers[1:], 1):
        if item and not (headers[i-1] in (item, ('notice',item[1]))):
            starts.append(i)
    return starts

def parse(s):
    s = s.strip()
    if re.fullmatch(r'(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,12})(?:\.[0-9]{1,2})?', s):
        return s.replace(',','')
    return None

def boxes(page, kind):
    words = []
    for *coords, word, _, _, _ in page.get_text('words'):
        rect = fitz.Rect(coords) * page.rotation_matrix
        words.append((rect,word))
    # Anchor on a full row label and take the first or last numeric column.
    h = kind=='h41'
    phrase = 'Reserve Bank credit' if h else 'Total outstanding'
    anchors = [r*page.rotation_matrix for r in page.search_for(phrase)]
    found = []
    for r in anchors:
        if r.x0 > page.rect.width*.25:
            continue
        candidates = [(b,s) for b,s in words if b.x0>page.rect.width*.37 and
                      -3 < b.y0-r.y0 < 29 and parse(s)]
        rows = []
        for b,s in sorted(candidates,key=lambda pair:pair[0].y0):
            if not rows or b.y0-rows[-1][0][0].y0>4:
                rows.append([])
            rows[-1].append((b,s))
        if len(rows)!=3 or any(len(row)<3 for row in rows):
            continue
        labels = []
        for row in rows:
            y = row[0][0].y0
            label = ''.join(t.lower() for b,t in words if b.x0<page.rect.width*.3 and abs(b.y0-y)<3.5)
            labels.append(re.sub('[^a-z]','',label))
        required = ('reservebankcredit','securitiesheldoutright','ustreasurysecurities') if h else (
            'totaloutstanding','revolving','nonrevolving')
        if tuple(labels)!=required:
            continue
        found.append([(min if h else max)(row,key=lambda x:x[0].x0) for row in rows])
    return found

def patch(page,rect,scale):
    clip = fitz.Rect(rect.x0-1,rect.y0,rect.x1+1,rect.y1)
    pix = page.get_pixmap(matrix=fitz.Matrix(scale,scale), clip=clip, colorspace=fitz.csGRAY)
    return Image.frombytes('L',(pix.width,pix.height),pix.samples)

def ocr(im):
    buf = io.BytesIO()
    ImageOps.expand(im,10,255).save(buf,format='PNG')
    result = subprocess.run(['tesseract','stdin','stdout','-l','eng','--psm','7',
                             '-c','tessedit_char_whitelist=0123456789,.'],
                            input=buf.getvalue(),capture_output=True,check=True,
                            env=dict(os.environ,OMP_THREAD_LIMIT='1'),timeout=12)
    return parse(result.stdout.decode())

def stack(images):
    canvas = Image.new('RGB',(280,168),'white')
    for i,im in enumerate(images):
        im.thumbnail((266,49),Image.Resampling.LANCZOS)
        canvas.paste(im,((280-im.width)//2,56*i+(56-im.height)//2))
    return canvas

def route(mode,rows):
    if mode not in ('ocr','select','all','retry'):
        raise ValueError('unknown mode')
    return mode=='all' or (mode=='select' and any(
        r['ink'] and r['native']!=r['ocr'] for r in rows))

def decide(mode,r):
    if not r['ink'] or r['native'] is None:
        return None,'no_visible_evidence'
    if mode!='all' and r['ocr']==r['native']:
        return r['ocr'],'ocr_matches_layer'
    if mode=='retry':
        return (r['retry'],'second_ocr_matches_layer') if r.get('retry')==r['native'] else (None,'second_ocr_disagrees')
    if mode=='ocr':
        return None,'ocr_disagrees_or_missing'
    if r.get('vlm')==r['native']:
        return r['vlm'],'vlm_matches_layer'
    return None,'vlm_disagrees_or_missing'

def extract(pdf,start,end,headers,mode,reader,mask,scale):
    tags = [h for h in headers[start:end] if h and h[0] in FIELDS]
    kind = tags[0][0] if len(set(tags))==1 else None
    item = dict(start=start+1,end=end,kind=kind,fields=[],vlm_ms=None)
    if not kind:
        return dict(item,reason='unrecognized_or_mixed')
    item.update(release=tags[0][1],unit='million_USD' if kind=='h41' else 'billion_USD')
    matches = [(i,table) for i in range(start,end) if headers[i] and headers[i][0]==kind
               for table in boxes(pdf[i],kind)]
    if len(matches)!=1:
        return dict(item,reason='ambiguous_or_missing_table')
    n,table = matches[0]
    item['page'] = n+1
    page = pdf[n]
    rows = item['fields']
    images = []
    for name,(b,s) in zip(FIELDS[kind],table,strict=True):
        low, high = (patch(page,b,k) for k in (scale,5))
        if mask:
            for im in (low,high):
                im.paste(255,(0,0,*im.size))
        images.append(high)
        rows.append(dict(name=name,box=[round(x,2) for x in b],native=parse(s),
                         ink=sum(high.histogram()[:170])>=12,ocr=ocr(low)))
    if mode=='retry':
        for row,im in zip(rows,images,strict=True):
            if row['ink'] and row['ocr']!=row['native']:
                row['retry']=ocr(im)
    if route(mode,rows):
        result = reader.read(stack(images))
        item.update(vlm_ms=result['ms'],vlm_tokens=result['tokens'])
        for row,v in zip(rows,result['values'],strict=True):
            row['vlm']=v
    for row in rows:
        row['value'],row['reason']=decide(mode,row)
    return item

def intake(data,mode='ocr',reader=None,mask=False,scale=2):
    started=perf_counter()
    if not data.startswith(b'%PDF-') or len(data)>8_000_000:
        raise ValueError('invalid input')
    with fitz.open(stream=data,filetype='pdf') as doc:
        if doc.needs_pass or not 1<=len(doc)<=80 or doc.is_repaired:
            raise ValueError('unsupported PDF')
        tags=[header(page.get_text()) for page in doc]
        signals=[evidence(page) for page in doc]
        old,_=combine(signals,[0]*(len(doc)-1))
        starts=split(tags)
        parts=[extract(doc,i,j,tags,mode,reader,mask,scale)
               for i,j in zip(starts,starts[1:]+[len(doc)],strict=True)]
        return dict(state='review_only',registration=False,pages=len(doc),
                    title_starts=[1]+[i+2 for i,x in enumerate(old) if x],
                    documents=parts,ms=round(1000*(perf_counter()-started),2))
