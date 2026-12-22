"""Portable four-PDF validation. Only the allowlisted synthetic fixtures can reach the mock."""
import json,sys,os,tempfile,traceback
from contextlib import closing
from pathlib import Path
from hashlib import sha256
from collections import Counter
from datetime import datetime
from time import perf_counter

ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/'pdf42'
sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image, ImageFilter, ImageOps
import torch,onnx,onnxruntime as ort
from data.page_dataset import page_tensor
from models.footer import footer_features
from models.recovery import batch_hints
from models import document, title_review
from extract.amount_review import ink_runs
from serving import digits41,crosscheck
from serving.intake import validate,LABELS
from serving.split_pdf import review_ranges
from serving.numeric_review import accept
from webapp import server
STAMP=datetime.fromisoformat('2026-12-14T15:00:00+00:00')
NAMES=('H07','H02','H06','N05')


def read_bytes(name,digest):
    b=(ASSETS/name).read_bytes()
    if sha256(b).hexdigest()!=digest:raise ValueError('fixture identity')
    return b


def session():
    blob=read_bytes('packet11-int8.onnx','481075ee8c888b044bcee9de10737f2d77c3d728b79c41367ab4ba21f6a7dea3')
    m=onnx.load_model_from_string(blob)
    hidden=next(n.output[0] for n in m.graph.node if n.op_type=='Flatten' and 'encoder' in n.output[0])
    m.graph.output.append(onnx.helper.make_tensor_value_info(hidden,onnx.TensorProto.FLOAT,['pages_count',512]))
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=opts.inter_op_num_threads=1
    return ort.InferenceSession(m.SerializeToString(),opts,providers=['CPUExecutionProvider']),hidden


def recognize(crop,lang='kor',scale=1,whitelist=''):
    import tesserocr
    im=crop.convert('L')
    if im.getextrema()==(255,255):return ''
    if scale!=1:im=im.resize((scale*im.width,scale*im.height),Image.Resampling.LANCZOS)
    with tesserocr.PyTessBaseAPI(path=os.path.relpath(ASSETS)+os.sep,lang=lang,psm=7) as api:
        if whitelist:api.SetVariable('tessedit_char_whitelist',whitelist)
        api.SetImage(im)
        return api.GetUTF8Text().strip()


def render(pdf,i,scale):
    with closing(pdf[i]) as p,closing(p.render(scale=scale)) as bitmap:
        return bitmap.to_pil().convert('RGB').copy()


def resolve_title(probabilities, readings, retry):
    joint, why = title_review.review(probabilities,readings)
    if joint>=0 or why=='invalid':
        return joint,why,False
    known = [title_review.normalize_title(t) for t in readings]
    matches = [v for v in known if v in title_review.TITLES]
    # A pair of competing valid titles stays blocked. Only try a third scale
    # if one original view is supported by a strong visual classification.
    if len(matches)!=1 or probabilities[title_review.TITLES.index(matches[0])]<.90:
        return joint,why,False
    last = retry()
    checked, reason = title_review.review(probabilities,[matches[0],last])
    return checked,reason,True


def fields(image,title,a):
    for i,slot in enumerate(LABELS[title]):
        y=516+126*i
        lb=[56,y+3,332,y+116]
        vb=[340,y+3,945,y+116]
        label=recognize(image.crop(lb),scale=2)
        cell=image.crop(vb).convert('L')
        row=dict(id=f'{a}-{i+1}',page=a,revision=1,label=label,value=recognize(cell,scale=2),
                 label_box=lb,value_box=vb,slot=slot)
        if slot=='신청금액':
            row['second']=recognize(ImageOps.autocontrast(cell.filter(
                ImageFilter.UnsharpMask(radius=2,percent=170,threshold=3))))
        if slot=='기업번호' and ''.join(label.split())==slot:
            v=[recognize(cell,'eng',scale,'0123456789') for scale in (1,2)]
            n=len(ink_runs(np.asarray(cell)))
            row.update(kor=row['value'],digit_views=v,runs=n,value=v[0] if accept(n,*v) else '')
        yield row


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
        sess,hidden=boundary
        logits,features=sess.run(['logits',hidden],{'pages':x.numpy(),'hints':h.numpy()})
        spans,issues=review_ranges(raw,logits.tolist())
        result['split']=dict(raw=raw,spans=spans,reasons=issues)
        if issues:
            result['adapted']=dict(packet_id=key[:16],revision=1,state='needs_review',issues=['footer'],fields={})
            return result
        for a,b in spans:
            texts=[recognize(pages[a-1].crop((10,51,327,101)),scale=i) for i in (2,3)]
            z=head(torch.from_numpy(features[a-1:b]),[(1,b-a+1)])
            joint,why,retried=resolve_title(z.softmax(1)[0].tolist(),texts,
                lambda:recognize(pages[a-1].crop((10,51,327,101)),scale=4))
            doc=dict(id=f'{key[:16]}-{a}-{b}',range=dict(first=a,last=b),
                     adapted=dict(joint=joint,reason=why,retried=retried),rows=[])
            result['docs'].append(doc)
            if joint>=0:doc['rows']=list(fields(render(pdf,a-1,3),joint,a))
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
    if expected['key']=='H02' and initial=='needs_review':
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
    return dict(pages=len(result['split']['raw']),docs=len(docs),title_retries=sum(d['adapted']['retried'] for d in docs),spans_match=split==expected['spans'],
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
    boundary=session()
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
    return dict(completed=True,model='synthetic' if fixture else '40 FP32',source='synthetic PDFs',
                all_expected=all(r['expected_outcome'] for r in rows),tesseract=tesserocr.tesseract_version().splitlines()[0],
                rows=rows)


if __name__=='__main__':
    try:
        answer=run(Path(sys.argv[1]),'--fixture' in sys.argv)
        Path(sys.argv[2]).write_text(json.dumps(answer,indent=2,ensure_ascii=True),encoding='utf-8')
    except Exception as exc:
        loc=traceback.extract_tb(exc.__traceback__)[-1]
        sys.exit('PDF stopped: '+type(exc).__name__+' '+loc.name+' '+str(loc.lineno))
