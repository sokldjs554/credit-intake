"""CPU stress fixture. Synthetic digits only; not evidence of Korean banking accuracy."""
from pathlib import Path
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
def generate(seed,n,fonts):
    rng=np.random.default_rng(seed)
    for i in range(n):
        font=ImageFont.truetype(fonts[int(rng.integers(len(fonts)))],int(rng.integers(17,38)))
        y=''.join(map(str,rng.integers(0,10,int(rng.integers(2,9)))))
        l,t,r,b=font.getbbox(y)
        h,w=b-t,r-l
        a=Image.new('L',(w,h),245)
        ImageDraw.Draw(a).text((-l,-t),y,fill=20,font=font)
        kind=['normal','tight','ruling','loose','blur','occlusion'][i%6]
        pad=max(1,round(h*.15))
        x=np.pad(np.asarray(a),{'loose':h//2,'tight':0}.get(kind,pad),constant_values=245)
        if kind=='ruling':x[-2:]=20
        if kind=='occlusion':x[:,x.shape[1]//2:x.shape[1]//2+max(2,h//5)]=220
        if kind=='blur':x=cv2.GaussianBlur(x,(7,7),1.4)
        x=np.clip(x+rng.normal(0,3,x.shape),0,255).astype(np.uint8)
        yield x,y,kind

def experiment():
    import time, json, hashlib
    import metrics37 as m,policy37 as p
    from credit29.reader import frozen
    from collections import Counter,defaultdict
    net=frozen(Path('run/models'),Path('run/logs'),['noise'])[1]['noise']
    dev=['DejaVuSans.ttf','DejaVuSerif.ttf','DejaVuSansMono.ttf']
    from train37 import partition
    import specialist
    held=['NotoSerif-Regular.ttf','OpenSans-Semibold.ttf','NotoSans-Bold.ttf']
    trained=specialist.load(net)
    seen=set()
    for seed,n,f in [(3701,360,dev),(3702,500,dev),
             (3703,1800,['LiberationSans-Regular.ttf','LiberationSerif-Regular.ttf','LiberationMono-Regular.ttf']),
             (3717,2400,['NotoSans-Regular.ttf','NotoMono-Regular.ttf','OpenSans-Regular.ttf'])]:
        seen.update(y for _,y,_ in generate(seed,n,f))
    seen.update(map(str,range(10000,15120)))
    seen.update(map(str,range(80000,80700)))
    seen.add('11')
    cal=[]
    for x,y,k in generate(3720,12000,dev):
        if y in seen or partition(y)!=7:continue
        seen.add(y)
        pred=p.exact(trained,x,True)
        score=p.priority(pred)
        cal.append(dict(score=max(0.,score),same=score>0,exact=pred.text==y))
        if len(cal)==200:break
    policy=m.calibrate(cal)
    bench=m.Bench(net,policy['threshold'],trained)
    buckets=defaultdict(Counter)
    for x,y,k in generate(3721,20000,held):
        if y in seen or partition(y)<8 or buckets[k]['n']>=150:continue
        seen.add(y)
        bench.add(x,y)
        bench.endpage(1)
        buckets[k]['n']+=1
        for key in m.METHODS:buckets[k][key]+=int(bench.states[key][-1]=='correct')
        if len(bench.scores)==900:break
    assert len(bench.scores)==900
    r=bench.report()
    r.update(domain='synthetic stress only, no real financial data',conditions_test=buckets,calibration=policy,
             policy_sha=hashlib.sha256(Path(p.__file__).read_bytes()).hexdigest(),test_fonts=held,
             trained_sha=trained.info['sha256'])
    print(json.dumps(r,indent=2,allow_nan=False))
if __name__=='__main__':experiment()
