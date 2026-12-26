"""Diagnostic without letter decoding. Both prompts train the same start classifier."""
import torch
from torch.nn.functional import normalize


def transform(x,mean):
    return normalize((x-mean).flatten(0,1))


def fit(x,y):
    # Dual linear ridge, regularization fixed at 1. Each pair contributes two rows.
    mean=x.mean((0,1))
    z=transform(x,mean)
    t=(2*y-1).repeat_interleave(2)
    alpha=torch.linalg.solve(z@z.T+torch.eye(len(z)),t)
    return dict(mean=mean,w=z.T@alpha)


def predict(x,state):
    return (transform(x,state['mean'])@state['w']).reshape(-1,2)
