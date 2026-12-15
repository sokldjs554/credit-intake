"""Stage 11. Separate calibration from development checks and paired timing."""
from pathlib import Path
from hashlib import sha256
import json, platform, runpy, statistics, time, zipfile
import numpy as np
import torch, torchvision, onnx, onnxruntime as ort

def require(ok, name):
    if not ok:
        raise AssertionError(name+' · 셀 2를 수정하고 2, 3번을 다시 실행하세요.')

def check_functions(user):
    Reader = user['PageCalibrationReader']
    feeds = [{'pages':i,'hints':i+1} for i in (1,4,8)]
    r = Reader(iter(feeds))
    for _ in range(2):
        require([r.get_next() for _ in range(5)]==feeds+[None,None],'보정 순서와 종료 처리')
        r.rewind()
    require(Reader([]).get_next() is None,'빈 보정 입력')
    summary = user['elapsed_summary']
    for x in [[1], [9,3,5,1],list(range(30,0,-1))]:
        original=x.copy()
        out=summary(x)
        require(x==original and out==dict(median_ms=statistics.median(x),
                p95_ms=sorted(x)[(95*len(x)+99)//100-1]),'중앙값과 p95')
    try:
        summary([])
    except ValueError:
        pass
    else:
        raise AssertionError('빈 측정 목록은 ValueError입니다.')
    print('보정 데이터 순회 및 시간 집계 확인',flush=True)

def prepare(api, sample, raw, groups):
    images=api['unpack'](sample['keys'],sample['payload'])
    halves=groups[:6],groups[6:]
    for fn in [lambda p:p['doc'],lambda p:p['key'],lambda p:sha256(images[p['key']].tobytes()).hexdigest()]:
        a,b=({fn(p) for group in part for p in group} for part in halves)
        require(a.isdisjoint(b),'보정과 개발 입력 중복')
    def feed(g):
        keys=[p['key'] for p in g]
        pairs=[(raw[l],raw[r]) for l,r in zip(keys,keys[1:])]
        return {'pages':api['normalized'](images,keys).numpy(),
                'hints':api['batch_hints'](pairs,api['footer_features']).numpy()}
    train,dev=([feed(g) for g in part] for part in halves)
    pairs=[api['make_pairs'](g) for g in halves[1]]
    assert sum(map(len,pairs))==65 and len(set(sum(pairs,[])))==22
    return train,dev,pairs

def graph_check(path):
    onnx.checker.check_model(str(path))
    g=onnx.load(str(path)).graph
    nodes={o:n for n in g.node for o in n.output}
    init={i.name:i for i in g.initializer}
    conv=[n for n in g.node if n.op_type=='Conv']
    require(len(conv)==20,'ResNet-18 Conv 20개')
    for n in conv:
        x,w=(nodes.get(k) for k in n.input[:2])
        require(all(v is not None and v.op_type=='DequantizeLinear' for v in [x,w]),'Conv 입력 QDQ')
        require(nodes[x.input[0]].op_type=='QuantizeLinear' and
                init[x.input[2]].data_type==onnx.TensorProto.UINT8,'활성값 QUInt8')
        weights=init[w.input[0]]
        require(weights.data_type==onnx.TensorProto.INT8 and
                list(init[w.input[1]].dims)==[weights.dims[0]],'출력 채널별 QInt8 가중치')
    head=[n for n in g.node if n.op_type in ('Gemm','MatMul')]
    require(len(head)==1 and init[head[0].input[1]].data_type==onnx.TensorProto.FLOAT,'분류층 FP32 보존')
    return len(conv)

def cpu_session(path):
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=2
    opts.inter_op_num_threads=1
    return ort.InferenceSession(str(path),sess_options=opts,providers=['CPUExecutionProvider'])

def compare(api, sessions, dev, pairs, missing):
    stats={k:dict(missed=0,extra=0,exact=0) for k in sessions}
    rows=[]
    for i,(f,labels) in enumerate(zip(dev,pairs),1):
        h=f['hints'].copy()
        if missing:
            h[:]=[0,0,0,1,1]
        z={k:api['ort_logits'](s,f['pages'],h) for k,s in sessions.items()}
        require(all(t.shape==(len(labels),) and np.isfinite(t).all() for t in z.values()),'출력 길이와 유한값')
        truth=np.array([v[2] for v in labels],dtype=bool)
        for k,t in z.items():
            stats[k]['missed']+=int(((t<0)&truth).sum())
            stats[k]['extra']+=int(((t>=0)&~truth).sum())
            stats[k]['exact']+=int(np.array_equal(t>=0,truth))
        for j,(_,_,label,kind) in enumerate(labels):
            a,b=float(z['fp32'][j]),float(z['int8'][j])
            rows.append(dict(packet=i,right_page=j+2,relation=kind,target=label,fp32=a,int8=b,flip=(a>=0)!=(b>=0)))
    return dict(stats=stats,flips=sum(r['flip'] for r in rows),max_delta=max(abs(r['fp32']-r['int8']) for r in rows),rows=rows)

def benchmark(api,user,sessions,f):
    x,h=f['pages'][:5],f['hints'][:4]
    run=api['ort_logits']
    raw={k:[] for k in sessions}
    for i in range(33):
        for k in (list(sessions) if i%2==0 else reversed(sessions)):
            start=time.perf_counter_ns()
            run(sessions[k],x,h)
            elapsed=(time.perf_counter_ns()-start)/1e6
            if i>=3:
                raw[k].append(elapsed)
    report={}
    for k,t in raw.items():
        summary=user['elapsed_summary'](t.copy())
        require(summary==dict(median_ms=statistics.median(t),p95_ms=sorted(t)[28]),'실측 집계 검증')
        report[k]=dict(raw_ms=t,**summary)
    return report

def run_quant(root,api,sample,raw,groups,hashes):
    from IPython.display import FileLink,display
    src=root/'quant_stage11.py'
    if not src.exists():
        raise FileNotFoundError('1번과 2번 셀을 먼저 실행하세요.')
    code=src.read_bytes()
    if any(line.lstrip().startswith(b'raise NotImplementedError') for line in code.splitlines()):
        print('2번의 네 곳을 작성한 뒤 2번과 3번 셀을 실행하세요. 이번에는 ZIP을 만들지 않았습니다.')
        return
    user=runpy.run_path(str(src))
    check_functions(user)
    digest=sha256(code).hexdigest()
    paths={'fp32':root/'packet11-fp32.onnx','int8':root/'packet11-int8.onnx'}
    old=torch.get_num_threads()
    try:
        torch.set_num_threads(2)
        train,dev,pairs=prepare(api,sample,raw,groups)
        enc,head=api['network'](root,sample)
        model=api['PacketBoundary'](enc,head,api['fuse']).eval()
        print('10단계 제출 코드로 FP32를 생성합니다.',flush=True)
        api['export_onnx'](model,torch.from_numpy(train[0]['pages'][:5]),
                           torch.from_numpy(train[0]['hints'][:4]),paths['fp32'])
        original=sha256(paths['fp32'].read_bytes()).hexdigest()
        print('r1 여섯 묶음으로 Conv 보정 중',flush=True)
        paths['int8'].unlink(missing_ok=True)
        user['quantize_cnn'](paths['fp32'],paths['int8'],user['PageCalibrationReader'](train))
        require(original==sha256(paths['fp32'].read_bytes()).hexdigest(),'FP32 원본 변경')
        count=graph_check(paths['int8'])
        sessions={k:cpu_session(v) for k,v in paths.items()}
        print('Conv',count,'개 확인 · 분류층 FP32 · r2에서 경계 비교 중',flush=True)
        results={}
        for condition in ('recorded','missing'):
            res=compare(api,sessions,dev,pairs,condition=='missing')
            print(condition,'판정 변화',res['flips'],'/ 65',flush=True)
            for k,row in res['stats'].items():
                print(k,'경계 누락',row['missed'],'과분할',row['extra'],'전체 일치',row['exact'],'/ 6')
            results[condition]=res
        print('5쪽 모델 단독 시간 측정 중 · 각 30회',flush=True)
        latency=benchmark(api,user,sessions,dev[0])
    finally:
        torch.set_num_threads(old)
    sizes={k:v.stat().st_size for k,v in paths.items()}
    for k,row in latency.items():
        print(k,sizes[k],'bytes · 중앙값',round(row['median_ms'],2),'ms · p95',round(row['p95_ms'],2),'ms')
    report=dict(stage='quant-v1',source_sha256=digest,inputs=hashes,synthetic=True,
        calibration='r1',development='r2',packets=6,positions=65,unique_pairs=22,
        conv_qdq=count,results=results,latency=latency,model_bytes=sizes,threads=2,timing_pages=5,warmups=3,
        model_sha256={k:sha256(v.read_bytes()).hexdigest() for k,v in paths.items()},
        python=platform.python_version(),torch=str(torch.__version__),ort=ort.__version__,onnx_version=onnx.__version__)
    dest=root/f'quant-local-{digest[:8]}.zip'
    tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('serving/quantize_packet.py',code)
        z.writestr('validation.json',json.dumps(report,ensure_ascii=False,allow_nan=False))
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None and z.read('serving/quantize_packet.py')==code
    tmp.replace(dest)
    print('검사 및 실측 완료 · 이번 실행의 ZIP',dest)
    display(FileLink(dest.name))
