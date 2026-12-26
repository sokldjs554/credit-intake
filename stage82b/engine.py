from stage82.engine import compare as baseline,setup,Pool,inspect,tick
from stage80.reader import fitz,np,slope,rotate,band,title
from .policy import routes,revise,classify

def refine(pdf,r,pool):
    start=tick()
    r=dict(r,stage82=r['new'],reread={})
    tasks=routes(r)
    if tasks:
        with fitz.open(stream=pdf,filetype='pdf') as f:
            if len(f)!=len(r['stage82'])+1:
                raise ValueError('different page count')
            for key,mode in tasks.items():
                p=f[int(key)-1]
                scale=min(960/p.rect.width,1800/p.rect.height)
                pix=p.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csGRAY)
                x=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)
                angle,_=slope(x)
                if .35<=abs(angle)<=5:
                    x=rotate(x,angle)
                if min(x.shape)<110:
                    cue=''
                else:
                    crop,psm=(x[:240,35:-35],11) if mode=='list' else (band(x),6)
                    cue=classify(mode,title(pool.readers[0],crop,psm)) if crop.size else ''
                r['reread'][key]=cue
    r['new']=revise(r)
    r['extra82b']=(tick()-start)/1e6
    return r

def compare(pdf,models,pool,notice=None):
    return refine(pdf,baseline(pdf,models,pool,notice),pool)

if __name__=='__main__':
    import json,sys,torch,argparse
    from pathlib import Path
    fitz.set_messages(stream=sys.stderr)
    p=argparse.ArgumentParser()
    p.add_argument('pdf',type=Path)
    p.add_argument('--notice',type=Path)
    p.add_argument('--root',type=Path,default=Path('local'))
    a=p.parse_args()
    torch.set_num_threads(1)
    with Pool() as pool:
        pdf=a.pdf.read_bytes()
        notice=a.notice.read_bytes() if a.notice else None
        r=compare(pdf,setup(a.root),pool,notice)
        result=inspect(pdf,dict(r,prior81=r['stage82']))
        result.update(baseline='82',reread=r['reread'],routes=routes(r))
        print(json.dumps(result,indent=2))
