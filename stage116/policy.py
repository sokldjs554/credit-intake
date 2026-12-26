"""Apply the independent image model conservatively. Never authorize registration."""
def combine(items,scores):
    out={}
    for x in items:
        k=x['packet'],x['right']
        if k in out or x['automatic_registration'] is not False:
            raise ValueError('invalid input')
        z=scores[k]
        lo,hi,v,a,b=[z[n] for n in ('vmin','vmax','v','cover','end')]
        if not (0<=lo<=v<=hi<=1 and 0<=a<=1 and 0<=b<=1):
            raise ValueError('invalid ensemble')
        old=x['old']
        guess=x['split']
        protected=x['protected'] or old!=guess
        # Require the cover and closing signals to agree independently of OCR
        # when restoring a missing start, especially outside the original queue.
        start=lo>=.9 and min(a,b)>=.7
        join=hi<=.1 and a<=.25 and b<=.5 and x['high']<.5
        reject=(guess==1 and hi<.25) or (guess==0 and lo>.75)
        changed=False
        if old!=guess:
            reason='previous_change'
        elif not guess and start:
            guess,reason,changed=1,'visual_restart',True
        elif guess and join and x['before_flag']:
            guess,reason,changed=0,'visual_link',True
        else:
            reason='disagreement' if reject else 'retain'
        agreed=(lo>=.8 and x['low']>=.8) if old else (hi<=.2 and x['high']<=.2)
        # Cancel earlier release when a separate visual model disagrees.
        release=bool(x['before_flag'] and not (protected or changed or reject) and
                     ((x['release'] and (v>=.5)==bool(old)) or
                      (agreed and x['risk']<.15)))
        flag=bool(protected or changed or reject or (x['before_flag'] and not release))
        out[k]=dict(packet=k[0],right=k[1],old=old,net=int(v>=.5),learned=x['split'],split=guess,
                    reason=reason,protected=protected,flag=flag,before_flag=x['before_flag'],
                    release=release,risk=x['risk'],conflict=reject,automatic_registration=False,**z)
    if set(out)!=set(scores):
        raise ValueError('extra scores')
    q=[x for x in out.values() if x['flag']]
    q.sort(key=lambda x:(not x['conflict'],x['old']==x['split'],not x['protected'],
                         -x['risk'],x['packet'],x['right']))
    for rank,x in enumerate(q,1):
        x['rank']=rank
    for x in out.values():
        x.setdefault('rank',0)
        x['overflow']=x['rank']>len(out)//5
    return out
