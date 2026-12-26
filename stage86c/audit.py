from stage86.audit import audit,table
from stage86b.plan import R as dev,jobs as former
from .plan import R,jobs

def files():
    for prefix,src,kw in [('dev-',dev,dict(plan=former,supplement=R/'development.jsonl')),('',R,dict(plan=jobs))]:
        result=audit(src/'output.jsonl',extended=True,safe=True,**kw)
        for name,rows in result.items():
            yield R/(prefix+name+'.csv'),table(rows).encode('utf-8-sig')

if __name__=='__main__':
    for path,data in files():path.write_bytes(data)
