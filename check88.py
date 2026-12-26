"""Offline verification. The optional argument accepts a GPU result for separate inspection."""
from pathlib import Path
import sys,hashlib,base64,json,ast,math
from stage83.replay import check
from stage86.audit import audit,table
from stage86b.audit import files as first
from stage86c.audit import files as second
from stage88.replay import files

ROOT=Path(__file__).resolve().parent
R=ROOT/'records'

def validate_gpu(data):
    doc=json.loads((R/'87/gpu87.ipynb').read_bytes())
    cell=ast.parse(''.join(doc['cells'][1]['source']))
    payload=ast.literal_eval(cell.body[-1].value)
    digest=hashlib.sha256(base64.b64decode(payload)).hexdigest()
    if data['stage']!=87 or data['sha256']!=digest or data['n']!=485:raise ValueError('wrong experiment')
    for k in ['torch_fp32','trt_fp16_allowed']:
        if k not in data:
            if k=='trt_fp16_allowed' and data.get('trt_error'):return 'GPU partial, TensorRT failure'
            raise ValueError('missing GPU run')
        for n in ['1','32']:
            row=data[k][n]
            t=sorted(row['ns'])
            if len(t)!=500 or any(type(z)!=int or z<=0 for z in t):raise ValueError('latency samples')
            p95=(t[474]*.95+t[475]*.05)/1000
            if not math.isclose(row['p95_us'],p95) or not math.isclose(row['p50_us'],(t[249]+t[250])/2000):raise ValueError('summary')
            if not 0<=row['correct']<=485 or not 0<=row['flips']<=485:raise ValueError('invalid counts')
            if abs(row['correct']-424)>row['flips']:raise ValueError('inconsistent flips')
    return 'GPU summary consistent'

def expect(ok,msg):
    if not ok:raise ValueError(msg)

def main():
    for line in (ROOT/'SHA256SUMS').read_text().splitlines() if (ROOT/'SHA256SUMS').exists() else []:
        sha,name=line.split('  ',1)
        expect(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==sha,name)
    expect(check(R/'82b/output.jsonl')==json.loads((R/'83/regression.json').read_bytes()),'83')
    for k,a in audit(R/'86/output.jsonl').items():
        expect((R/'86'/(k+'.csv')).read_bytes()==table(a).encode('utf-8-sig'),k)
    for batch in [first,second]:
        for p,data in batch():expect(p.read_bytes()==data,p)
    for k,s in files(R/'88/live'):
        expect((R/'88'/k).read_bytes()==s.encode('utf-8-sig'),k)
    flow=json.loads((R/'88/flow.json').read_bytes())
    expect(not flow['external_registration'] and len(flow['faults'])==11,'flow')
    expect(flow['faults']['concurrent']['rows']==1,'duplicates')
    from stage87.audit import summarize
    gpu=json.loads((R/'87/gpu87-result.json').read_bytes())
    expect(summarize(gpu)==(R/'87/gpu87.csv').read_text(),'T4 measurements')
    print('T4 records checked against frozen CPU logits and 2000 latency samples.')
    print('Saved decisions verified. No new inference or registration performed.')
    if len(sys.argv)>1:print(validate_gpu(json.loads(Path(sys.argv[1]).read_bytes())))

if __name__=='__main__':main()
