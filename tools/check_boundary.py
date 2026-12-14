from pathlib import Path
from hashlib import sha256
import json
import platform
import runpy
import zipfile
import torch
from torch import nn
from torchvision.models.resnet import ResNet, BasicBlock
import torchvision


def verify_boundary(student, batch):
    left,right,targets = batch
    fuse,net,loss = (student[k] for k in ['pair_features','BoundaryNet','boundary_loss'])
    tests = []
    def require(label, ok):
        if not ok:
            raise AssertionError(label+' 검사 실패 · 셀 2를 수정하고 2와 3을 다시 실행하세요.')
        tests.append(label)
        print('통과 ·',label)

    x = torch.tensor([[1.,-2.],[3.,4.]])
    y = torch.tensor([[3.,-1.],[-1.,5.]])
    expected = torch.tensor([[1.,-2.,3.,-1.,2.,1.,3.,2.],[3.,4.,-1.,5.,4.,1.,-3.,20.]])
    require("특징 결합 순서와 값",torch.equal(fuse(x,y),expected))
    pair = net(use_pair=True).cpu().eval()
    single = net(use_pair=False).cpu().eval()

    def structure(m,d):
        enc = m.encoder
        return (isinstance(enc,ResNet) and isinstance(enc.fc,nn.Identity)
            and sum(isinstance(layer, ResNet) for layer in m.modules())==1
            and all(len(layer)==2 and all(isinstance(block,BasicBlock) for block in layer)
                    for layer in [enc.layer1,enc.layer2,enc.layer3,enc.layer4])
            and isinstance(m.head,nn.Linear) and m.head.in_features==d and m.head.out_features==1)

    require("ResNet-18 한 개씩과 분류층 입력 폭",structure(pair,2048) and structure(single,512))
    single.encoder.load_state_dict(pair.encoder.state_dict())
    with torch.no_grad():
        a,b = left[:2],right[:2]
        l,r = pair.encoder(a),pair.encoder(b)
        captured = []
        hook = pair.head.register_forward_pre_hook(lambda module, args: captured.append(args[0].clone()))
        try:
            pred = pair(a,b)
        finally:
            hook.remove()
        require("양쪽 순서와 공유 특징 추출",len(captured)==1 and
                torch.allclose(captured[0],fuse(l,r),atol=1e-5,rtol=1e-4))
        require("두 쪽 로짓에 추가 변환 없음",pred.shape==(2,) and
                torch.allclose(pred,pair.head(captured[0]).reshape(2),atol=1e-5))
        encoded = []
        hook = single.encoder.register_forward_pre_hook(lambda module,args: encoded.append(args[0].clone()))
        try:
            baseline = single(a,b)
        finally:
            hook.remove()
        require("한 쪽은 오른쪽만 인코딩",len(encoded)==1 and torch.equal(encoded[0],b) and
                baseline.shape==(2,) and torch.allclose(baseline,single.head(r).reshape(2),atol=1e-5))
        require("배치 1 차원 유지",all(m(a[:1],b[:1]).shape==(1,) for m in [single,pair]))
        require("8쌍 입력과 출력",all(m(left,right).shape==targets.shape==(8,) for m in [single,pair]))

    z = torch.tensor([-100.,100.,0.,1.],requires_grad=True)
    t = torch.tensor([1.,0.,1.,0.])
    value = loss(z,t)
    require("큰 로짓과 평균 손실",isinstance(value,torch.Tensor) and value.ndim==0 and
            torch.isfinite(value) and torch.allclose(value,torch.nn.functional.binary_cross_entropy_with_logits(z,t)))
    value.backward()
    require("손실 기울기",z.grad is not None and torch.allclose(z.grad,(z.detach().sigmoid()-t)/len(z)))

    # Training-mode gradient smoke test. Weights are discarded afterwards.
    pair.train()
    pair.zero_grad(set_to_none=True)
    logits = pair(left[:2],right[:2])
    result = loss(logits,targets[:2])
    result.backward()
    def has_gradient(param):
        g = param.grad
        return g is not None and torch.isfinite(g).all().item() and g.abs().sum().item()>0
    require("CNN과 분류층까지 역전파",has_gradient(pair.encoder.conv1.weight) and has_gradient(pair.head.weight))
    print(f"검사 {len(tests)}/10 통과")
    return tests, {'single_input':single.head.in_features,'pair_input':pair.head.in_features,
                   'batch_size':len(targets),'backward_batch':len(logits)}


def run_boundary(src, batch, hashes):
    from IPython.display import FileLink, display
    if not src.is_file():
        raise FileNotFoundError("편집한 노트북에서 셀 1과 2를 순서대로 실행하세요.")
    code=src.read_bytes()
    if any(line.lstrip().startswith(b"raise NotImplementedError") for line in code.splitlines()):
        print("2번 셀의 네 부분을 작성하고 2번과 3번을 다시 실행하세요.")
        return
    old=torch.get_num_threads()
    try:
        torch.set_num_threads(2)
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(14)
            passed,summary = verify_boundary(runpy.run_path(str(src)),batch)
    finally:
        torch.set_num_threads(old)
    print("구조 및 역전파만 확인했습니다. 모델 성능은 측정하지 않았습니다.")
    digest = sha256(code).hexdigest()
    record = dict(stage="boundary-v1",source_sha256=digest,previous=hashes,tests=passed,
                  summary=summary,python=platform.python_version(),torch=str(torch.__version__),
                  torchvision=str(torchvision.__version__),seed=14,synthetic=True,weights=None,
                  optimizer_steps=0)
    dest=src.parent/f"boundary-local-{digest[:8]}.zip"
    tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('models/boundary.py',code)
        z.writestr('validation.json',json.dumps(record,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None and z.read('models/boundary.py')==code
    tmp.replace(dest)
    print("이번 실행에서 나온 파일",dest)
    display(FileLink(dest.name))
