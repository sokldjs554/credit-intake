"""Offline contract checks followed by a small, auditable transfer-learning run."""
from hashlib import sha256
from pathlib import Path
import json
import math
import platform
import runpy
import zipfile
import urllib.request
import torch
import torchvision
from torch import nn

WEIGHTS_URL = "https://download.pytorch.org/models/resnet18-f37072fd.pth"
WEIGHTS_SHA = "f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec"


def load_backbone(path):
    if not path.exists():
        print("공식 ResNet-18 가중치 다운로드 중 · 약 45 MB",flush=True)
        temp = path.with_suffix(".download")
        try:
            with urllib.request.urlopen(WEIGHTS_URL,timeout=90) as response:
                buf = response.read(50_000_000)
        except OSError as e:
            raise RuntimeError("가중치를 받지 못했습니다. Internet을 켜고 1~3번을 실행하세요. 오프라인 검사만 원하면 셀 1에서 False로 바꾸세요.") from e
        if sha256(buf).hexdigest()!=WEIGHTS_SHA:
            raise ValueError("공식 가중치 해시 불일치. 파일을 사용하지 않습니다.")
        temp.write_bytes(buf)
        temp.replace(path)
    if sha256(path.read_bytes()).hexdigest()!=WEIGHTS_SHA:
        raise ValueError("캐시된 가중치가 다릅니다. 해당 파일을 확인하세요. "+str(path))
    state = torch.load(path,map_location='cpu',weights_only=True)
    return {k:v for k,v in state.items() if not k.startswith("fc.")}


def require(ok, label):
    if not ok:
        raise AssertionError(label+" 검사 실패 · 셀 2를 고친 뒤 2와 3을 다시 실행하세요.")


class Probe(nn.Module):
    def __init__(self):
        super().__init__()
        self.w = nn.Parameter(torch.tensor(0.3))
        self.trace = []

    def forward(self, left, right):
        self.trace.append((self.training,torch.is_grad_enabled()))
        return (left+right)*self.w


def check_loops(student, loss_fn, factory):
    configure, train, evaluate = [student[k] for k in ("configure_training","train_epoch","evaluate")]
    passed = []
    def verify(label,ok):
        require(ok,label)
        print("통과 ·",label)
        passed.append(label)
    model = factory(use_pair=True)
    model.requires_grad_(False)
    for flag in [False,True,False]:
        model.eval()
        configure(model,flag)
        correct = all(p.requires_grad == (k.startswith('head.') or (flag and k.startswith('encoder.layer4.')))
                      for k,p in model.named_parameters())
        active = model.training and model.head.training and not any(m.training for m in model.encoder.modules()
                                                   if isinstance(m,nn.BatchNorm2d))
        label = "마지막 블록과 분류층" if flag else ("다시 동결" if passed else "분류층만 학습")
        verify(label, correct and active)
    del model
    loader = [(torch.tensor([0.,1.]),torch.tensor([1.,-3.]),torch.tensor([0.,1.])),
              (torch.tensor([2.]),torch.tensor([1.]),torch.tensor([1.]))]
    probe = Probe()
    opt = torch.optim.SGD(probe.parameters(),lr=.1)
    ref = 0.3
    total = 0.
    for a,b,y in loader:
        v=a+b
        pred=v*ref
        total+=float(torch.nn.functional.binary_cross_entropy_with_logits(pred,y,reduction='sum'))
        ref-=.1*float(((pred.sigmoid()-y)*v).mean())
    device = torch.device('cpu')
    loss = train(probe,loader,opt,loss_fn,device)
    verify("배치마다 기울기 초기화와 갱신",probe.trace==[(True,True)]*2 and abs(probe.w.item()-ref)<1e-6)
    verify("학습 샘플 기준 평균",isinstance(loss,float) and abs(loss-total/3)<1e-6)
    probe.trace.clear()
    before = probe.w.item()
    vloss,logits = evaluate(probe,loader,loss_fn,device)
    verify("검증 모드와 기울기 차단",probe.trace==[(False,False)]*2 and not probe.training and before==probe.w.item())
    expected = torch.tensor([1.,-2.,3.])*before
    verify("검증 로짓 순서와 모양",isinstance(logits,torch.Tensor) and logits.shape==(3,) and
           logits.device.type=='cpu' and not logits.requires_grad and torch.allclose(logits,expected))
    verify("검증 샘플 기준 평균",isinstance(vloss,float) and abs(vloss-loss_fn(expected,torch.tensor([0.,1.,1.])).item())<1e-6)
    for fn,args,name in [(train,(probe,[],opt,loss_fn,device),"빈 학습 입력"),
                         (evaluate,(probe,[],loss_fn,device),"빈 검증 입력")]:
        try:
            fn(*args)
        except ValueError:
            verify(name,True)
        else:
            verify(name,False)
    print(f"학습 코드 검사 {len(passed)}/10 통과")
    return passed


def state_parts(model):
    digests = {name:sha256() for name in ['early','layer4','head','buffers']}
    for k,tensor in model.named_parameters():
        group = 'head' if k.startswith('head.') else ('layer4' if k.startswith('encoder.layer4.') else 'early')
        digests[group].update(tensor.detach().cpu().numpy().tobytes())
    for _,tensor in model.named_buffers():
        digests['buffers'].update(tensor.detach().cpu().numpy().tobytes())
    return {k:v.hexdigest() for k,v in digests.items()}


def prepare_inputs(images,api):
    groups=api['fixtures']()
    training,dev=groups[:6],groups[6:]
    docs=lambda gs:{p['doc'] for g in gs for p in g}
    api['check_split'](list(docs(training)),list(docs(dev)))
    def pixels(gs):
        return {sha256(images[p['key']].tobytes()).digest() for g in gs for p in g}
    require(not pixels(training).intersection(pixels(dev)),"학습과 확인용 이미지 중복")
    raw=[p for g in training for p in api['make_pairs'](g)]
    unique=api['unique_train'](raw)
    by_packet=[api['make_pairs'](g) for g in dev]
    validation=[p for group in by_packet for p in group]
    require((len(unique),len(validation))==(22,65),"개발 자료 크기")
    # Fixed ImageNet channel normalization after the student's white padding.
    def loader(rows):
        ds=api['PagePairDataset'](rows,images)
        mean=torch.tensor([.485,.456,.406]).view(1,3,1,1)
        std=torch.tensor([.229,.224,.225]).view(1,3,1,1)
        return [((a-mean)/std,(b-mean)/std,y) for a,b,y in api['make_loader'](ds,8)]
    batches=[]
    for phase in range(2):
        rows=[p for i in range(3) for p in api['sample_batch'](unique,8,14+phase*3+i)]
        batches.append(loader(rows))
    return batches,loader(validation),by_packet


def diagnose(logits,groups):
    rows=[r for g in groups for r in g]
    require(logits.shape==(len(rows),) and torch.isfinite(logits).all(),"검증 출력")
    wrong=[int(z>=0)!=r[2] for z,r in zip(logits.tolist(),rows)]
    counts={k:sum(w and r[3]==k for w,r in zip(wrong,rows))
            for k in ['same_type','cross_type','continue']}
    exact=offset=0
    for g in groups:
        exact+=int(not any(wrong[offset:offset+len(g)]))
        offset+=len(g)
    return dict(missed_same=counts['same_type'],missed_cross=counts['cross_type'],
                false_splits=counts['continue'],exact_packets=exact)


def transfer(student,images,api,path):
    weights=load_backbone(path)
    batches,dev,groups=prepare_inputs(images,api)
    device=torch.device('cpu')
    results={}
    for paired in [False,True]:
        torch.random.default_generator.manual_seed(14)
        model=api['BoundaryNet'](use_pair=paired).to(device)
        model.encoder.load_state_dict(weights,strict=True)
        nn.init.zeros_(model.head.weight)
        nn.init.zeros_(model.head.bias)
        key='pair' if paired else 'single'
        runs=[]
        for phase,lr in enumerate([.001,.0001]):
            print(key,"분류층" if phase==0 else "마지막 블록까지 미세조정",flush=True)
            student['configure_training'](model,bool(phase))
            opt=torch.optim.SGD([p for p in model.parameters() if p.requires_grad],lr=lr)
            before=state_parts(model)
            loss=student['train_epoch'](model,batches[phase],opt,api['boundary_loss'],device)
            after=state_parts(model)
            changed=sorted(k for k in before if before[k]!=after[k])
            require(changed==(['head'] if not phase else ['head','layer4']),"실제 갱신 범위와 BatchNorm 고정")
            vloss,logits=student['evaluate'](model,dev,api['boundary_loss'],device)
            require(after==state_parts(model) and math.isfinite(loss) and math.isfinite(vloss),"검증 중 상태 보존과 유한 손실")
            counts=diagnose(logits,groups)
            print("변경",changed,"학습 손실",round(loss,5),"개발 손실",round(vloss,5))
            print("놓친 동종 경계",counts["missed_same"],"놓친 이종 경계",counts["missed_cross"],
                  "잘못 자른 곳",counts["false_splits"],"전체가 맞은 묶음",counts["exact_packets"],"/ 6")
            runs.append(dict(lr=lr,steps=len(batches[phase]),changed=changed,train_loss=loss,
                             development_loss=vloss,diagnostics=counts,development_logits=logits.tolist()))
        results[key]=runs
        del opt,model
    return dict(weights_sha256=WEIGHTS_SHA,train_packets=6,train_unique=22,
                development_packets=6,development_pairs=65,seeds=[14,15,16,17,18,19],
                common_templates=True,threshold_logit=0,runs=results)


def run_training(root,online,api,images,hashes):
    from IPython.display import FileLink, display
    src=root/'train_stage05.py'
    if not src.is_file():
        raise FileNotFoundError("편집한 노트북에서 1번과 2번을 먼저 실행하세요.")
    code=src.read_bytes()
    if any(line.lstrip().startswith(b"raise NotImplementedError") for line in code.splitlines()):
        print("2번 셀의 세 함수를 작성하고 셀 2와 3을 다시 실행하세요.")
        return
    student=runpy.run_path(str(src))
    threads=torch.get_num_threads()
    try:
        torch.set_num_threads(2)
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(14)
            tests=check_loops(student,api['boundary_loss'],api['BoundaryNet'])
            result=transfer(student,images,api,root/'resnet18-f37072fd.pth') if online else None
    finally:
        torch.set_num_threads(threads)
    digest=sha256(code).hexdigest()
    record=dict(stage='train-v1',source_sha256=digest,previous=hashes,tests=tests,
                transfer=result,synthetic=True,python=platform.python_version(),
                torch=str(torch.__version__),torchvision=str(torchvision.__version__))
    mode='transfer' if result else 'checks'
    dest=root/f"train-{mode}-{digest[:8]}.zip"
    tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr("training/train.py",code)
        z.writestr("validation.json",json.dumps(record,ensure_ascii=False,indent=2,allow_nan=False))
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None and z.read("training/train.py")==code
    tmp.replace(dest)
    print("가상 서식에서 학습과 미세조정 완료 · 일반화 성능 평가 전" if online else "코드 검사만 완료 · 사전학습 가중치 실험 미실행")
    print("이번 실행에서 나온 파일",dest)
    display(FileLink(dest.name))
