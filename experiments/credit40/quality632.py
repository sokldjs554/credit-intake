"""Stage 36.3. Determine page eligibility before looking at geometry or model output."""
import io
import json
import zipfile
from collections import Counter
from PIL import Image
import credit33 as c
import schema632 as shape

# Keep Pillow's decompression guard active. Work on one image at its native size.
MAX_PIXELS = min(89_478_485, Image.MAX_IMAGE_PIXELS or 89_478_485)

def targets(raw):
    """No box read until the complete digit eligibility vector has been constructed."""
    doc=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=shape.unique)
    image,rows=shape.containers(doc)
    groups=[]
    total=0
    for row in rows:
        polys,boxes=shape.grouped(row)
        nums=[]
        for p in polys:
            if isinstance(p,dict) and any(shape.norm(k)=='text' for k in p):
                t=shape.take(p,'text')
                c.require(shape.take(row,'text',default=t)==t,'서로 다른 텍스트 후보')
            else:
                t=shape.take(row,'text')
            y=c.number(t)
            nums.append(y if 2<=len(y)<=8 else None)
        total+=sum(y is not None for y in nums)
        groups.append((row,polys,boxes,nums))
    return image,groups,total

def unique_box(p,boxes):
    exact=[j for j,b in enumerate(boxes) if b==p]
    if exact:return exact
    return [j for j,b in enumerate(boxes) if b is not None and
            all(abs(u-v)<=2+shape.EPS for u,v in zip(p,b))]

def recover(groups,wh,reject):
    # Conservative fallback for a failed legacy page only. No positional zip,
    # no guessing a missing box, no clipping and no correction of label text.
    ok=[]
    for row,pp,bb,nums in groups:
        if not any(nums):continue
        boxes=[]
        for b in bb:
            try:boxes.append(shape.rect(b))
            except c.Stop:boxes.append(None)
        # Track competition for the same bbox, including from non-target regions.
        claims=Counter()
        pending=[]
        for p,y in zip(pp,nums,strict=True):
            try:
                poly,_=shape.polygon(p,row)
            except c.Stop as exc:
                if y:reject['repeated_vertex' if '중복 꼭짓점' in str(exc) else 'invalid_polygon']+=1
                continue
            if not shape.inside(poly,wh):
                if y:reject['outside_or_empty_polygon']+=1
                continue
            ids=unique_box(poly,boxes)
            claims.update(ids)
            if not y:continue
            if len(ids)!=1:
                reject['ambiguous_box' if ids else 'no_matching_box']+=1
                continue
            j=ids[0]
            if not shape.inside(boxes[j],wh):
                reject['outside_or_empty_box']+=1
                continue
            pending.append((j,y))
        for j,y in pending:
            if claims[j]!=1:
                reject['shared_box']+=1
            else:
                ok.append((shape.bounds(boxes[j]),y))
    freq=Counter(b for b,_ in ok)
    reject.update({'duplicate_region':sum(n for n in freq.values() if n>1)})
    return [(b,y) for b,y in ok if freq[b]==1]

def inspect_label(raw):
    image,groups,total=targets(raw)
    reject=Counter()
    try:
        wh,rows=shape.parse(raw)
        c.require(len(rows)==total,'숫자 대상 수 불일치')
        return wh,rows,total,reject,None
    except c.Stop as exc:
        msg=str(exc)
        reason='other_geometry'
        if '이미지 크기' in msg:reason='size'
        if '다각형이 원본' in msg:reason='outside_or_empty_polygon'
        if '중복 꼭짓점' in msg:reason='repeated_vertex'
    try:
        wh=shape.integer(shape.take(image,'width','imagewidth')),shape.integer(shape.take(image,'height','imageheight'))
    except c.Stop:
        wh=(0,0)
    if min(wh)<=0:
        reject['invalid_metadata_size']=total
        return wh,[],total,reject,'invalid_size'
    if wh[0]*wh[1]>MAX_PIXELS:
        reject['safety_limit']=total
        return wh,[],total,reject,'over_safety_limit'
    # Still check native dimensions against the actual image before using it.
    rows=recover(groups,wh,reject)
    c.require(len(rows)+sum(reject.values())==total,'숫자 라벨 회계 불일치')
    return wh,rows,total,+reject,reason

def load_image(read,member,wh):
    try:
        data=read(member)
        with Image.open(io.BytesIO(data),formats=['PNG','JPEG']) as im:
            if im.size!=wh:return None,'dimension_mismatch'
            # Ordinary JPEG has no n_frames in Pillow 10.4 or 13.
            if getattr(im, 'n_frames', 1) != 1 or getattr(im, 'is_animated', False):
                return None,'multi_frame'
            if im.width*im.height>MAX_PIXELS:return None,'safety_limit'
            return im.convert('L'),None
    except (Image.DecompressionBombError,Image.DecompressionBombWarning,MemoryError):
        return None,'image_memory_limit'
    except (c.Stop,zipfile.BadZipFile,OSError,EOFError,SyntaxError,ValueError):
        return None,'image_read_error'

def audit():
    return dict(scan=Counter(),legacy_flags=Counter(),selected=Counter(),invalid_cells=Counter(),
                failed_pages=Counter(),affected_pages=Counter())

def candidate(raw,stats):
    wh,rows,n,errors,reason=inspect_label(raw)
    stats['scan']['checked']+=1
    if reason:stats['legacy_flags'][reason]+=1
    if not n:
        stats['scan']['no_numeric_text']+=1
        return None
    q=stats['selected']
    q['pages']+=1
    q['numeric_cells']+=n
    if wh[0]*wh[1]>32_000_000:q['above_32mp']+=1
    if reason:q['legacy_flagged']+=1
    if errors:
        q['invalid_geometry_pages']+=1
        stats['invalid_cells'].update(errors)
    if reason and not errors:q['flagged_but_all_cells_valid']+=1
    return wh,rows,n

def checked_pages(chosen,images,rd,stats):
    for i,(k,h,wh,rows,n) in enumerate(chosen,1):
        if i==1 or i%25==0:print('고정 표본 처리',i,'/',len(chosen),flush=True)
        if not rows:
            stats['failed_pages']['no_usable_region']+=1
            continue
        page,err=load_image(rd,images[k],wh)
        if err:
            stats['failed_pages'][err]+=1
            stats['invalid_cells'][err]+=len(rows)
            continue
        if len(rows)<n:stats['affected_pages']['partial']+=1
        if page.width*page.height>32_000_000:stats['selected']['large_header_verified']+=1
        try:
            yield page,rows
        finally:
            page.close()

def reconcile(report,stats):
    q=stats['selected']
    count=report['counts']
    bad=sum(stats['invalid_cells'].values())
    dup=count['excluded_page_cells']+count['repeated_crops']
    c.require(q['pages']==count['selected_pages']+sum(stats['failed_pages'].values()),'페이지 수 불일치')
    c.require(q['numeric_cells']==bad+dup+report['n'],'숫자 대상 합계 불일치')
    before=report['metrics']['all/noise']
    after=report['metrics']['all/vote']
    for k in ('noise','pad','vote'):
        m=report['metrics']['all/'+k]
        c.require(m['correct']+m['wrong']+m['hold']==report['n'],'모델별 채점 합계 불일치')
    report['quality']=stats
    report['balance']=dict(targets=q['numeric_cells'],scored=report['n'],duplicates=dup,unscorable=bad)
    report['sensitivity']=dict(correct_gain_min=after['correct']-before['correct']-bad,
                 wrong_change_max=after['wrong']-before['wrong']+bad)
    report['robust_improvement']=(after['correct']-before['correct']>bad and
                                  after['wrong']-before['wrong']+bad<=0)
