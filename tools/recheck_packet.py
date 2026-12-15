"""Replay stage 10 with the exact submitted source and the frozen notebook inputs."""
import ast, json, math, platform, statistics, sys
from hashlib import sha256
from pathlib import Path
import torch, torchvision, onnx, onnxruntime as ort
import numpy as np
from tools.check_packet import verify_packet
from tools.check_train import WEIGHTS_SHA, load_backbone
from tools.check_dataset import unpack
from models.footer import fuse, footer_features
from models.recovery import batch_hints
from data.page_dataset import page_tensor
from serving import export_packet

ROOT = Path(__file__).resolve().parents[1]

def frozen():
    cells = json.loads((ROOT/'notebooks/10-onnx.ipynb').read_text())['cells']
    tree = ast.parse(''.join(cells[-1]['source']))
    sample, = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
               and isinstance(n.targets[0], ast.Name) and n.targets[0].id == 'sample']
    sub = json.loads((ROOT/'records/10/submission.json').read_text())
    head = sha256(b''.join(np.asarray(sample[k],dtype='<f4').tobytes() for k in ('weight','bias'))).hexdigest()
    assert head == json.loads((ROOT/'records/09/recheck.json').read_text())['head_sha256']['14-False']
    assert sub['inputs'] == dict(head=head, weights=WEIGHTS_SHA,
        images=sha256(sample['payload'].encode()).hexdigest(),
        source=sha256((ROOT/'models/recovery.py').read_bytes()).hexdigest())
    assert sub['source_sha256'] == sha256((ROOT/'serving/export_packet.py').read_bytes()).hexdigest()
    raw = json.loads((ROOT/'records/07/inputs.json').read_text())['raw']
    assert [raw[k] for k in sample['order']] == sample['raw']
    return sample, sub, raw

def network(cache, sample):
    encoder = torchvision.models.resnet18(weights=None)
    encoder.fc = torch.nn.Identity()
    encoder.load_state_dict(load_backbone(cache/'resnet18-f37072fd.pth'),strict=True)
    head = torch.nn.Linear(2053,1)
    with torch.no_grad():
        head.weight.copy_(torch.tensor(sample['weight']))
        head.bias.copy_(torch.tensor(sample['bias']))
    return encoder.eval(), head.eval()

def normalized(images, keys):
    t = torch.stack([page_tensor(images[k]) for k in keys])
    return (t-torch.tensor([.485,.456,.406])[None,:,None,None])/torch.tensor([.229,.224,.225])[None,:,None,None]

def check_record(sub):
    assert [o['pages'] for o in sub['outputs']] == [2,5,13,20]
    for o in sub['outputs']:
        pt, ref, out = (np.array(o[k]) for k in ('torch','original','onnx'))
        assert pt.shape == ref.shape == out.shape == (o['pages']-1,)
        assert np.allclose(pt,ref,atol=1e-4) and np.isfinite(out).all()
        assert np.abs(pt-out).max() == o['max_error'] <= 1e-4
        assert int(((ref>=0)!=(out>=0)).sum()) == o['flips'] == 0
    for r in sub['latency'].values():
        x = r['raw_ms']
        assert len(x)==30 and all(math.isfinite(t) and t>0 for t in x)
        assert statistics.median(x)==r['median_ms'] and sorted(x)[28]==r['p95_ms']
    print('Median reduction (%)',100*(1-sub['latency']['onnx']['median_ms']/sub['latency']['torch']['median_ms']))

def replay(cache):
    sample, sub, _ = frozen()
    check_record(sub)
    torch.set_num_threads(2)
    enc, head = network(cache,sample)
    pages = normalized(unpack(sample['keys'],sample['payload']),sample['order'])
    hints = batch_hints(list(zip(sample['raw'],sample['raw'][1:])),footer_features)
    record = verify_packet(vars(export_packet),enc,head,fuse,pages,hints,cache/'packet-fp32.onnx')
    check_record(record)
    assert sub['tests']==record['tests']
    diffs = {k:max(float(np.abs(np.array(a[k])-b[k]).max()) for a,b in
             zip(record['outputs'],sub['outputs'])) for k in ['torch','onnx','original']}
    assert max(diffs.values())<=1e-4
    record.update(source_sha256=sub['source_sha256'],inputs=sub['inputs'],python=platform.python_version(),
        torch=str(torch.__version__),ort=ort.__version__,onnx_version=onnx.__version__,synthetic=True,
        vs_submission_max_delta=diffs,same_graph_hash=record['onnx_sha256']==sub['onnx_sha256'])
    print(diffs,record['same_graph_hash'],record['onnx_bytes'])
    (cache/'recheck.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':
    replay(Path(sys.argv[1]) if len(sys.argv)>1 else Path.cwd())
