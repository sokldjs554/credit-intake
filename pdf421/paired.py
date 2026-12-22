"""Audit both execution paths on identical synthetic inputs. Reference chosen before scoring."""
from stage42.pdf_job import (
    ASSETS, NAMES, STAMP, batch_hints, crosscheck, digits41, document, fields,
    footer_features, page_tensor, read_bytes, recognize, render, resolve_title,
    review_ranges, server, title_review, validate,
)
from collections import Counter
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import json, tempfile
import numpy as np
import torch, onnx, onnxruntime as ort

def session(reference):
    blob=read_bytes('packet11-int8.onnx','481075ee8c888b044bcee9de10737f2d77c3d728b79c41367ab4ba21f6a7dea3')
    m=onnx.load_model_from_string(blob)
    hidden=next(n.output[0] for n in m.graph.node if n.op_type=='Flatten' and 'encoder' in n.output[0])
    m.graph.output.append(onnx.helper.make_tensor_value_info(hidden,onnx.TensorProto.FLOAT,['pages_count',512]))
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=opts.inter_op_num_threads=1
    # Keep Q/DQ nodes and avoid architecture-dependent integer convolution fusions.
    if reference:
        opts.graph_optimization_level=ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    return ort.InferenceSession(m.SerializeToString(),opts,providers=['CPUExecutionProvider']),hidden



def decide(probs, texts, read):
    known = title_review.TITLES
    norm = title_review.normalize_title
    j, reason, retried = resolve_title(probs,texts,lambda:read(4))
    if j >= 0 or reason == 'invalid':
        return j, reason, retried
    # Never break a conflict between different supported titles.
    votes = [norm(s) for s in texts]
    if retried:
        votes.append(norm(read(4)))
    valid = [s for s in votes if s in known]
    if len(set(valid))>1:
        return -1, 'competing_titles', retried
    if len(valid)>=2 or max(probs)<.90:
        return -1, reason, retried
    for scale in (1,4,5):
        if scale==4 and retried:
            continue
        s = norm(read(scale))
        if s in known:
            valid.append(s)
    if len(set(valid))>1:
        return -1, 'competing_titles', True
    if len(valid)<2:
        return -1, 'insufficient_title', True
    j, why = title_review.review(probs,valid[:2])
    return j, ('extra_scales' if j>=0 else why), True


def inspect_title(page, native, reference, a, b):
    cache = {}
    def read(scale):
        if scale not in cache:
            cache[scale] = recognize(page.crop((10,51,327,101)),scale=scale)
        return cache[scale]
    initial = [read(2),read(3)]
    old, why, _ = resolve_title(native, initial, lambda:read(4))
    ref, ref_reason, _ = resolve_title(reference, initial, lambda:read(4))
    joint, reason, retry = decide(reference,initial,read)
    # Save only class indices for supported titles and diagnostic categories.
    def label(text):
        clean = title_review.normalize_title(text)
        if not clean:
            return 'blank'
        return title_review.TITLES.index(clean) if clean in title_review.TITLES else 'other'
    trace = dict(first=a,last=b,ocr={str(k):label(v) for k,v in cache.items()},
                 native_probabilities=native,reference_probabilities=reference,
                 old=old,old_reason=why,reference=ref,reference_reason=ref_reason,
                 chosen=joint,reason=reason)
    return dict(joint=joint,reason=reason,retried=retry,trace=trace)

@torch.inference_mode()
def analyze(data,boundary,head,reader):
    import pypdfium2 as pdfium
    key=sha256(data).hexdigest()
    result=dict(sha256=key,received_at=STAMP.isoformat(),docs=[])
    with closing(pdfium.PdfDocument(data)) as pdf:
        if not 2<=len(pdf)<=20:raise ValueError('unsupported PDF')
        pages=[render(pdf,i,1) for i in range(len(pdf))]
        raw=[recognize(im.crop((250,421,332,459)),'eng',4,'0123456789/') for im in pages]
        x=torch.stack([page_tensor(im) for im in pages])
        x=(x-torch.tensor([.485,.456,.406])[None,:,None,None])/torch.tensor([.229,.224,.225])[None,:,None,None]
        h=batch_hints(list(zip(raw,raw[1:])),footer_features)
        native,reference=boundary
        sess,hidden=native
        logits,features=sess.run(['logits',hidden],{'pages':x.numpy(),'hints':h.numpy()})
        spans,issues=review_ranges(raw,logits.tolist())
        result['split']=dict(raw=raw,spans=spans,reasons=issues)
        ref_sess,ref_hidden=reference
        ref_logits,ref_features=ref_sess.run(['logits',ref_hidden],{'pages':x.numpy(),'hints':h.numpy()})
        other,other_issues=review_ranges(raw,ref_logits.tolist())
        result['parallel']=dict(split_match=(other==spans and issues==other_issues),
            max_feature_difference=float(np.max(np.abs(features-ref_features))))
        if not result['parallel']['split_match']:
            result['adapted']=dict(packet_id=key[:16],revision=1,state='needs_review',issues=['split_conflict'],fields={})
            return result
        if issues:
            result['adapted']=dict(packet_id=key[:16],revision=1,state='needs_review',issues=['footer'],fields={})
            return result

        for a,b in spans:
            def predict(values):
                return head(torch.from_numpy(values[a-1:b]),[(1,b-a+1)]).softmax(1)[0].tolist()
            adapted=inspect_title(pages[a-1],predict(features),predict(ref_features),a,b)
            doc=dict(id=f'{key[:16]}-{a}-{b}',range=dict(first=a,last=b),adapted=adapted,rows=[])
            result['docs'].append(doc)
            if adapted['joint']>=0:
                doc['rows']=list(fields(render(pdf,a-1,3),adapted['joint'],a))
    result['adapted']=validate(result['docs'],len(raw),key[:16],STAMP,'adapted')
    crosscheck.apply(data,result,reader)
    return result


def test_case(data,expected,boundary,head,reader):
    start=perf_counter()
    result=analyze(data,boundary,head,reader)
    elapsed=round(1000*(perf_counter()-start),2)
    docs=result['docs']
    initial=result['adapted']['state']
    checks=Counter(row['crosscheck']['status'] for doc in docs for row in doc['rows'] if 'crosscheck' in row)
    # Fixed human action for the mixed test case, only after the hold.
    quarantined=False
    if expected['key']=='H02' and initial=='needs_review' and 'duplicate:application' in result['adapted']['issues']:
        try:
            server.validate_quarantine(result,4,'모의 검수 · 타사 신청서')
            quarantined=True
        except ValueError:
            pass
    decision=result['adapted']
    fields=decision['fields']
    split=[list(v) for v in result['split']['spans']]
    classes=[d['adapted']['joint'] for d in docs]
    ok=split==expected['spans'] and classes==expected['types']
    exact=all(fields.get(k)==expected[k] for k in ('name','number','amount'))
    normal=expected['key'] in ('H07','H02')
    ready=decision['state']=='ready'
    record=dict(result=result,key=expected['key'])
    writes=0
    passed=False
    if ready:
        # The oracle protects the local test sink. Never feed it back to inference.
        if normal and exact and ok and checks['agree']>=4 and (expected['key']=='H07' or quarantined):
            writes=server.register(record)['rows']
            passed=writes==1 and server.register(record)['rows']==1
    else:
        try:server.register(record)
        except ValueError:
            passed=(expected['key']=='H06' and 'footer' in decision['issues']) or (
                expected['key']=='N05' and ok and any(k!='agree' for k in checks))
        else:raise RuntimeError('hold bypass')
    return dict(parallel=result['parallel'],trace=[d['adapted']['trace'] for d in docs],
                pages=len(result['split']['raw']),docs=len(docs),title_retries=sum(d['adapted']['retried'] for d in docs),spans_match=split==expected['spans'],
                classes_match=classes==expected['types'],evidence=checks,initial=initial,
                quarantined=quarantined,after=decision['state'],issues=decision['issues'],
                ready_fields_match=exact if ready else None,analysis_ms=elapsed,rows=writes,
                expected_outcome=bool(passed),with_mock_ms=round(1000*(perf_counter()-start),2))


def run(path,fixture=False):
    import tesserocr
    torch.set_num_threads(1)
    forward=digits41.cpu_model(path,fixture=fixture)
    read_bytes('kor.traineddata','6b85e11d9bbf07863b97b3523b1b112844c43e713df8b66418a081fd1060b3b2')
    read_bytes('eng.traineddata','7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2')
    specs=json.loads(read_bytes('cases.json','38004acc9949a15bc2650f34ce7395af236400a4fdcf7a3c8b3a16a5344977ba'))
    boundary=(session(False),session(True))
    head=document.DocumentHead()
    head.load_state_dict({k:torch.tensor(v) for k,v in json.loads(read_bytes('heads.json','27213bdb1e74e59d4095a41815df768ec389351a30b8975bcc2c5864d1c5be76'))['adapted'].items()})
    head.eval()
    rows=[]
    for i in range(2):
        for key in NAMES:
            data=read_bytes(key+'.pdf',specs[key]['sha256'])
            with tempfile.TemporaryDirectory() as temp:
                server.LEDGER=Path(temp)
                row=test_case(data,specs[key],boundary,head,(forward,'synthetic' if fixture else '40 FP32'))
            print('PDF',i+1,key,row['after'],dict(row['evidence']),row['rows'],flush=True)
            rows.append(dict(key=key,repeat=i+1,**row))
    return dict(version='42.1',completed=True,onnxruntime=ort.__version__,
                passed=sum(r['expected_outcome'] for r in rows),
                registration='synthetic loopback only',model='synthetic' if fixture else '40 FP32',source='synthetic PDFs',
                all_expected=all(r['expected_outcome'] for r in rows),tesseract=tesserocr.tesseract_version().splitlines()[0],
                rows=rows)
