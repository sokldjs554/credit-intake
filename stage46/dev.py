from pathlib import Path
import sys
import numpy as np
from stage46.corpus import manifest,references
from stage46.propose import Index
import torch
torch.set_num_threads(1)
docs=references(Path(sys.argv[1]),Path(sys.argv[2]))
model=Index(Path(sys.argv[3]),docs)
# Development only, references from the same packet removed.
rows=[*manifest('22/field-manifest.json')['groups']]+[[r['key'] for r in g['documents']] for g in manifest('25/forms.json')]
sim=model.keys@model.keys.T
keys=np.array([k for k,v in docs.items() for _ in v[2]])
for packets in (rows[:12],rows[12:]):
 y=[];v=[]
 for g in packets:
  ind=np.flatnonzero(np.isin(keys,g))
  ix=ind[1:];train=np.flatnonzero(~np.isin(keys,g))
  sims=sim[ix][:,train]
  top=np.argsort(-sims,axis=1)[:,:5]
  vals=np.take_along_axis(sims,top,axis=1)
  w=np.exp((vals-vals[:,:1])/.032)
  v.extend(((w*model.labels[train][top]).sum(1)/w.sum(1)).tolist())
  y.extend(model.labels[ix])
 for t in (.4,.5,.6):
  a=np.array(y);b=np.array(v)>=t
  print(t,sum(a*b),sum((1-a)*b),sum(a*(1-b)))
