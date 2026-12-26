from stage86.audit import audit,table,R as dev
from .plan import R,jobs

def files():
    for prefix,src,kw in [('dev-',dev,dict(supplement=R/'development.jsonl')),('',R,dict(plan=jobs))]:
        result=audit(src/'output.jsonl',extended=True,**kw)
        for name,rows in result.items():
            yield R/(prefix+name+'.csv'),table(rows).encode('utf-8-sig')

if __name__=='__main__':
    for path,data in files():path.write_bytes(data)
