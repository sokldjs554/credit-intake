"""Offline synthetic smoke test, using the stage 36 replay environment."""
import sys, json
from pathlib import Path
root=Path(sys.argv[1])
sys.path.insert(0,str(root/'stage42'))
import run as R
import study as s
from experiments.margins import fixtures
from tempfile import TemporaryDirectory
R.torch.set_num_threads(1)
R.cv2.setNumThreads(1)
b=R.base
def load(typ,path):return b.load_model(typ,path,b.sha(path))
vit=load(R.eng.StripViT,b.BASE/'strip.pt')
cnn=load(b.AmountNet,b.BASE/'print37.pt')
fp=R.eng.Runner(R.eng.session(root/'models/synthetic-digits.onnx'))
with TemporaryDirectory() as t:
 ref=b.reference(Path(t))
 batches=[[],[],[],[]]
 for i,(_,y,views) in enumerate(fixtures()):
    # Each string belongs to just one group. Vary the order and nuisance condition.
    a=views[['normal','wide','blur','ruling'][i%4]]
    batches[(i//4)%4].append((a,y))
 data=[ [rows[i:i+4] for i in range(0,len(rows),4)] for rows in batches ]
 diagnostic=s.diagnose(vit,fp,data[2])
 nets,loss=s.train_pair(cnn,vit,batches[0])
 combo=[fp,*nets]
 weights=s.fit_ranker(combo,data[1])
 q=s.get_queue(combo,weights,data[2])
 cut=s.lock_cut(q)
 ev=s.evaluate(combo,vit,weights,ref['rule'],cut,data[3])
 rep=dict(synthetic=True,sizes=list(map(len,batches)),diagnostic=diagnostic,loss=loss,gate=s.policy(q,cut),eval=ev)
 Path(sys.argv[2]).write_text(json.dumps(rep,indent=2))
 print(rep['sizes'],diagnostic['first_reason'],cut,ev['review'])
