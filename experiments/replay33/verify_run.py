from pathlib import Path
from hashlib import sha256
import json,sys
root=Path("run")
def digest(p):return sha256(p.read_bytes()).hexdigest()
def check():
    logs=root/'logs'
    paired=json.loads((logs/'paired.json').read_text())
    policy=json.loads((logs/'freeze.json').read_text())
    if paired['freeze']!=digest(logs/'freeze.json') or paired['n']!=757 or policy['cal']!=200:return False
    for name in ['rawaug','res']:
        if digest(root/'models'/(name+'.pt'))!=policy['models'][name]['sha256']:return False
    print('저장된 두 가중치 확인 · 30버전과 해시 일치',policy['reference_bytes_match'])
    print('보정 임계값',policy['threshold'],'· 32단계',policy['policy32']['threshold'])
    return True
if __name__=='__main__':
    try:sys.exit(0 if check() else 1)
    except (OSError,ValueError,KeyError):sys.exit(1)
