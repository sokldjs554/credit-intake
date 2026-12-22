"""Read private inputs locally, aggregate paired decisions, never adjust the threshold."""
import argparse, json, os, sys, subprocess, time
from pathlib import Path
from collections import Counter
import numpy as np
from compare_local import run, frozen, sha, write
import credit33 as local
EXPECTED=(4132,1088,679,2365)
def check(m):
    return tuple(m[k] for k in ['n','correct','wrong','hold'])==EXPECTED and round(m['cer']*100,2)==64.11

def evaluate(paths,root,dest):
    logs=root/'logs'
    pin=sha(logs/'freeze.json')
    local.require(json.loads((logs/'paired.json').read_text())['freeze']==pin,'보정 후 정책이 바뀌었습니다.')
    p,nets=frozen(root/'models',logs)
    local.require(sha(Path('my_policy32.py'))=='ccb15a82dae42b2ff57f7e058834acb7269b7383b0dfc821117c38eaf4b54508','32단계 정책 소스 불일치')
    ver=subprocess.check_output(['tesseract','--version'],stderr=subprocess.DEVNULL).decode().splitlines()[0].split()[-1]
    print('비교 시작 · 71301 · Tesseract',ver,'· 고정된 임계값',p['threshold'],p['policy32']['threshold'],flush=True)
    pairs={name:Counter() for name in ('print_to_res','res_to_review','res_to_policy32','review_to_policy32')}
    def infer(crop):
        outputs=run(nets,np.asarray(crop),p)
        outputs['print']=local.tesseract(crop)
        return outputs
    def observe(decisions):
        for name in pairs:
            a,b=name.split('_to_')
            pairs[name][decisions[a]+'_'+decisions[b]]+=1
        n=sum(pairs['print_to_res'].values())
        if n%200==0: print('숫자 판독',n,'칸',flush=True)
    start=time.perf_counter()
    r=local.evaluate(paths,'71301',infer,observe=observe)
    local.require(sha(logs/'freeze.json')==pin,'실행 도중 정책 변경')
    n=r['counts']['eligible']
    local.require(n>0 and all(m['n']==n for k,m in r['metrics'].items() if k.startswith('all/')),'같은 칸에서 비교되지 않았습니다.')
    ok=check(r['metrics']['all/print'])
    r.update(stage='33-paired',base='9060f18',all_models_same_crops=True,previous_row_identity_verified=False,
             elapsed_seconds=round(time.perf_counter()-start,2),prior_aggregate_matches=ok,policy_sha256=pin,
             policy32_sha256=sha(Path('my_policy32.py')),policy32=p['policy32'],review_threshold=p['threshold'],
             reference_bytes_match=p['reference_bytes_match'],runtime=p['runtime'],tesseract=ver,transitions=pairs)
    dest.mkdir(mode=0o700,parents=True,exist_ok=True)
    output=dest/('comparison-71301-'+str(time.time_ns())+'.json')
    write(output,r)
    print('동일 입력 비교 ·',n,'칸 · 기존 기준선 집계 일치',ok)
    if not ok: print('주의 · 이전 집계와 달라 이번 실행의 동시 측정 결과로만 비교하세요.')
    if not p['policy32']['feasible']:print('주의 · 32단계 보정 한도를 만족하지 못해 policy32는 전량 보류합니다.')
    for name in ('print','noise','rawaug','res','review','policy32'):
        v=r['metrics']['all/'+name]
        risk='미정의' if v['risk'] is None else format(v['risk'],'.2%')
        print(name,'정답',v['correct'],'오기입',v['wrong'],'보류',v['hold'],'CER',format(v['cer'],'.2%'),'통과 중 오류',risk,'칸당 p50(ms)',v['p50_crop_ms'])
    print('로컬 집계 · ~/credit33-results/'+output.name)
    print('주어진 영역의 숫자 OCR입니다. 손글씨·신청액만의 성능으로 해석할 수 없습니다.')
    return r

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('--vs',type=Path)
    p.add_argument('--vl',type=Path)
    p.add_argument('--auto',action='store_true')
    args=p.parse_args()
    paths=local.find_pair(Path.home()/'Downloads','71301',args.vs,args.vl,not(args.auto or args.vs or args.vl))
    evaluate(paths,Path('run'),Path.home()/'credit33-results')
if __name__=='__main__':
    try:main()
    except local.Stop as e:sys.exit('확인 필요 · '+str(e))
    except Exception as e:sys.exit('비교 미완료 · '+type(e).__name__+' · 원본과 개인 경로는 출력하지 않습니다.')
