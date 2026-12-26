"""Score an independently rerun 86c batch using the frozen plan."""
from pathlib import Path
import sys
from stage86.audit import audit,table
from stage86c.plan import jobs
if __name__=='__main__':
    out=Path(sys.argv[2])
    out.mkdir(exist_ok=False,parents=True)
    for name,rows in audit(Path(sys.argv[1]),plan=jobs,extended=True,safe=True).items():
        (out/(name+'.csv')).write_bytes(table(rows).encode('utf-8-sig'))
