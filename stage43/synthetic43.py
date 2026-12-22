"""Linux reproducibility fixture. Previously seen synthetic text only, no private models."""
import sys, tempfile, json
from pathlib import Path
kit=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(kit/'stage42'))
import inputs as d
import compare43 as t
import pdf43
from margins import fixtures

d.check_code()
t.torch.set_num_threads(1)
d.job.cv2.setNumThreads(1)
r=d.base.BASE
net=d.base.load_model(d.base.AmountNet,r/'print37.pt',d.base.sha(r/'print37.pt'))
vit=d.base.load_model(d.eng.StripViT,r/'strip.pt',d.base.sha(r/'strip.pt'))
split=[[],[],[],[]]
for i,(_,y,views) in enumerate(fixtures()):
    split[(i//4)%4].append((views[['normal','wide','blur','ruling'][i%4]],y))
pages=[[part[i:i+4] for i in range(0,len(part),4)] for part in split]
train=split[0]
students,loss=d.st.train_pair(net,vit,train)
old=d.base.reference(Path.cwd())['rule']
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    nets,info=t.save_export(students[0],train,folder)
    t.bench(nets,info,train,folder)
    rule,cal=t.fit(old,*[t.queue(nets['torch'],part,old) for part in pages[1:3]])
    result=dict(synthetic=True,loss=loss,info=info,gate=cal,cut=rule['cut'],
                synthetic_test=t.eval_group(nets,pages[3],rule))
    target=Path(sys.argv[2]).resolve()
    target.write_text(json.dumps(result,indent=2,allow_nan=False))
    if '--pdf' in sys.argv:
        result['pdf']=pdf43.run(kit,nets,rule)
        target.write_text(json.dumps(result,indent=2,allow_nan=False))
