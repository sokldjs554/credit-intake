"""Load a separate CPU reader without mutating the pinned baseline."""
import copy,hashlib,json
from pathlib import Path
import torch
import numpy as np

def load(net):
    folder=Path(__file__).parent
    p=folder/'print37.pt'
    sha=hashlib.sha256(p.read_bytes()).hexdigest()
    meta=json.loads((folder/'train37.json').read_text())
    if sha!=meta['weights_sha'] or meta['source_sha']!=net.info['sha256']:
        raise ValueError('checkpoint mismatch')
    other=copy.deepcopy(net)
    other.net.load_state_dict(torch.load(p,map_location='cpu',weights_only=True))
    other.net.eval()
    other.info['sha256']=sha
    other.read(np.zeros((40,100),np.uint8))
    return other
