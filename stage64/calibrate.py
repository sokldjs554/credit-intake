"""Calibrate logits on held-out institutions and allocate an uncertainty queue."""
import math


def prob(z):
    return 1/(1+math.exp(-max(-60,min(60,z))))


def fit(logits, targets):
    if len(logits)!=len(targets) or set(targets)!={0,1}:
        raise ValueError("calibration needs both classes")
    # Ridge-regularized Platt scaling with positive slope. Newton update in two dimensions.
    a,b = 1.,0.
    for _ in range(35):
        u,v,h,j,k = 2*(a-1),2*b,2.,0.,2.
        for x,y in zip(logits,targets):
            p = prob(a*x+b)
            w = p*(1-p)
            u += (p-y)*x
            v += p-y
            h += w*x*x
            j += w*x
            k += w
        det = h*k-j*j
        a,b = max(.05,a-.5*(k*u-j*v)/det),b-.5*(h*v-j*u)/det
    margins = sorted(abs(prob(a*x+b)-.5) for x in logits)
    return dict(a=a,b=b,margin=margins[int(len(margins)*.30)])


def apply(z, params):
    if not math.isfinite(z):
        raise ValueError("invalid logit")
    p = prob(params['a']*z+params['b'])
    return dict(split=int(p>=.5),review=abs(p-.5)<params['margin'],p=p,raw=prob(z))


def metrics(pairs):
    n = len(pairs)
    if not n:
        raise ValueError("empty scores")
    buckets = [[] for _ in range(10)]
    err = 0.
    for p,y in pairs:
        if not 0<=p<=1 or y not in (0,1):
            raise ValueError("bad probability")
        err += (p-y)**2
        buckets[min(9,int(p*10))].append(p-y)
    return dict(brier=round(err/n,6),ece=round(sum(abs(sum(b)) for b in buckets)/n,6))
