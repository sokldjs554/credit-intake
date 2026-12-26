from stage80.reader import fitz,np,slope,rotate,title
from stage85.engine import compare as first,setup,runtime,Pool,tick
from .policy import cue,routes,recover

def refine(pdf,r,pool):
    t=tick()
    obs={}
    plan=routes(r)
    if plan:
        with fitz.open(stream=pdf,filetype='pdf')as f:
            if len(f)!=len(r['new'])+1:raise ValueError('alignment')
            for index,mode in plan.items():
                p=f[int(index)-1]
                z=min(960/p.rect.width,1500/p.rect.height)
                pix=p.get_pixmap(matrix=fitz.Matrix(z,z),colorspace=fitz.csGRAY)
                x=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)
                angle,_=slope(x)
                if .35<=abs(angle)<=5:x=rotate(x,angle)
                crop=x[:290,45:-45]
                obs[index]=cue(mode,title(pool.readers[0],crop,11)) if crop.size else ''
    return dict(r,observations=obs,final=recover(r,obs),extra_ms86=(tick()-t)/1e6)

def compare(pdf,models,pool,head,notice=None):
    return refine(pdf,first(pdf,models,pool,head,notice),pool)
