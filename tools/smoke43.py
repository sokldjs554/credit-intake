"""Exercise the extracted launcher with substitutes for protected inputs and the PDF receiver.

Run in credit33-replay with the parent of credit42 and credit43 as the argument.
No changes are made to the actual Windows results folder or the deployed kit.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import sys

base=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(base/'credit43'))
import start43
kit=start43.checked_kit(base)
import inputs as d
import compare43 as t
from margins import fixtures

d.job.torch.set_num_threads(1)
path=d.base.BASE/'print37.pt'
net=d.base.load_model(d.base.AmountNet,path,d.base.sha(path))
data=[(v['normal'],y) for _,y,v in fixtures()]
pages=[[],[],[],[data[128:186]],[data[186:240]],[data[240:270]],[data[270:]]]


def simulate_pdf(root,nets,rule,folder):
    assert root==kit and set(nets)=={'torch','fp32','int8'}
    assert all(net.forward(t.np.zeros((1,1,32,160),t.np.float32)).shape==(1,40,11) for net in nets.values())
    return {'completed':True,'demo_stub':True}


with (TemporaryDirectory() as tmp,
      patch.object(d.base,'locate',return_value=dict(cnn=0,vit=0,fp32=0)),
      patch.object(d,'restore',return_value=(net,data[:128],{})),
      patch.object(start43,'do_pdf',simulate_pdf),
      patch.object(start43,'compact_check',return_value={'synthetic':True})):
    root=Path(tmp)
    sample=dict(groups={'43':{'balance':{'scored':30}}},selection_hash='synthetic')
    with patch.object(d,'collect',return_value=(pages,sample)):
        start43.run(base,root)
    start43.run(base,root,True)
    a=json.loads(next(root.glob('comparison-43-*.json')).read_bytes())
    b=json.loads(next(root.glob('pdf-only-43-*.json')).read_bytes())
    assert a['pdf']==b['pdf'] and a['fresh']['n']==30 and a['memory_complete']
    assert a['conversion']['reloaded']
    (next(root.glob('private-43-*'))/'ocr-fp32.onnx').write_bytes(b'changed')
    try:
        start43.run(base,root,True)
    except d.c.Stop:
        print('Synthetic launcher and reload OK. Changed model blocked.')
    else:
        raise ValueError('integrity')
