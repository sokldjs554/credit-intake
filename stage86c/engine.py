import argparse,sys,json,torch
from pathlib import Path
from hashlib import sha256
from stage65.infer import report
from stage86b.engine import compare as base,setup,Pool,runtime,tick,fitz,np,slope,rotate,title
from .policy import routes,adjacent,appendix,decide

def refine(pdf,r,pool):
    t=tick()
    obs={};cache={}
    plan=routes(r)
    if plan:
        with fitz.open(stream=pdf,filetype='pdf')as f:
            if len(f)!=len(r['new'])+1:raise ValueError('alignment')
            def crop(page,where):
                key=(page,where)
                if key not in cache:
                    p=f[page-1]
                    z=min(960/p.rect.width,1500/p.rect.height)
                    pix=p.get_pixmap(matrix=fitz.Matrix(z,z),colorspace=fitz.csGRAY)
                    x=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)
                    angle,_=slope(x)
                    if .35<=abs(angle)<=5:x=rotate(x,angle)
                    c=x[-65:,-115:] if where=='folio' else x[:290,45:-45]
                    cache[key]=title(pool.readers[0],c,6 if where=='folio' else 11) if c.size else ''
                return cache[key]
            for k,mode in plan.items():
                i=int(k)
                obs[k]=(adjacent(crop(i-1,mode),crop(i,mode))if mode=='folio' else appendix(crop(i,mode)))
    return dict(r,checks=obs,safe=decide(r,obs),extra_ms86c=(tick()-t)/1e6)

def compare(pdf,models,pool,head,notice=None):
    return refine(pdf,base(pdf,models,pool,head,notice),pool)

def inspect(pdf,r):
    def view(k):return report(dict(outputs=r[k],ocr=r['ocr']))
    return dict(pdf=sha256(pdf).hexdigest(),guard=view('new'),new=view('safe'),automatic_registration=False,
                prob=r['p84'],title_checks=r['observations'],secondary_checks=r['checks'])

if __name__=='__main__':
    fitz.set_messages(stream=sys.stderr)
    p=argparse.ArgumentParser()
    p.add_argument('pdf',type=Path)
    p.add_argument('--notice',type=Path)
    p.add_argument('--root',type=Path,default=Path('local'))
    a=p.parse_args()
    torch.set_num_threads(1)
    with Pool() as pool:
        pdf=a.pdf.read_bytes()
        r=compare(pdf,setup(a.root),pool,runtime(),a.notice.read_bytes() if a.notice else None)
        print(json.dumps(inspect(pdf,r),ensure_ascii=False,indent=2))
