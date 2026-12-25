"""Confirmation policy after stage 79. Preserve review for every contested change."""
def refine(r,weight=.25):
    output=[]
    for i,(base,a,p) in enumerate(zip(r['prior78'],r['first79'],r['window'],strict=True)):
        g=r['visual'][i+1]['geom']
        sparse=0<g[-1]<.15 and g[4]<.1 and g[1]>.09
        series=a['reason']=='heading_series'
        veto=series and sparse and max(p['single'],p['context'])<.5
        cover=sparse and g[6]>.8
        parallel=sparse and any(
            abs(r['visual'][j]['geom'][0]-g[0])<.035
            and abs(r['visual'][j]['geom'][1]-g[1])<.035
            and r['visual'][j]['geom'][4]<.1 for j in (i,i+2) if j<len(r['visual']))
        result=dict(a,flags=a['flags'].copy())
        if veto:
            result.update(split=base['split'],reason='sparse_veto',flags=base['flags']+['sparse_veto'])
        if cover or parallel:
            result['flags'].append('sparse_cover' if cover else 'similar_heading')
            result['priority']=round(a['priority']+weight,8)
        if result['flags']:
            result.update(review=True,decision=None)
        output.append(result)
    return output
