"""Fit a portable ensemble with packet-grouped cross-validation on prior records only."""
import json,sys
from pathlib import Path
from stage120.data import reference
from .signals import inputs,packets
from .layout import DEVELOPMENT


def samples(root):
    for name in DEVELOPMENT:
        for v,i,s,g,args in packets(name,root):
            rows,features=inputs(*args)
            for x,r,y in zip(features,rows,reference(s,g),strict=True):
                yield dict(source=name,group=s['issuers'][i-1],packet=i,condition=v,truth=y,**r),x


def fit(root):
    from sklearn.ensemble import ExtraTreesClassifier
    from sklearn.model_selection import GroupKFold
    import sklearn
    import numpy as np
    rows,x=zip(*samples(root))
    x=np.asarray(x)
    y=np.array([r['truth'] for r in rows])
    groups=np.array([r['group'] for r in rows])
    probs=np.full(len(x),np.nan)
    def estimator():
        return ExtraTreesClassifier(n_estimators=160,min_samples_leaf=3,max_depth=12,
                  max_features=.35,random_state=121,n_jobs=1)
    for fold,(a,b) in enumerate(GroupKFold(n_splits=6).split(x,y,groups)):
        if set(groups[a])&set(groups[b]):raise ValueError('overlap')
        probs[b]=estimator().fit(x[a],y[a]).predict_proba(x[b])[:,1]
        for j in b:rows[j]['fold']=fold
    if not np.isfinite(probs).all():raise ValueError('missing folds')
    for r,q in zip(rows,probs):r['p121']=round(float(q),7)
    with (root/'development.jsonl').open('x') as f:
        for r in rows:print(json.dumps(r,ensure_ascii=False),file=f)
    model=estimator().fit(x,y)
    def encode(tree):
        t=tree.tree_
        return [[int(l),int(h),int(k),float(z),round(float(v[1]/v.sum()),9)] for l,h,k,z,v in
               zip(t.children_left,t.children_right,t.feature,t.threshold,t.value[:,0,:],strict=True)]
    out=dict(inputs=x.shape[1],train=len(x),positives=int(y.sum()),groups=len(set(groups)),
             sklearn=sklearn.__version__,trees=[encode(t) for t in model.estimators_])
    from .policy import predict
    if not np.allclose(model.predict_proba(x)[:,1],[predict(v,out) for v in x],atol=1e-6,rtol=0):
        raise ValueError('export drift')
    with (root/'forest.json').open('x') as f:json.dump(out,f,separators=(',',':'))
    print({k:v for k,v in out.items() if k!='trees'})


if __name__=='__main__':fit(Path(sys.argv[1]))
