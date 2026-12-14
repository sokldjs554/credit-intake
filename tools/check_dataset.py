from pathlib import Path
from hashlib import sha256
import runpy
import platform
import zipfile
import lzma
import base64
import json
from PIL import Image, ImageOps
import torch
import numpy as np


def unpack(keys, payload):
    pixels = lzma.decompress(base64.b64decode(payload))
    n = 336*470*3
    if len(pixels) != len(keys)*n:
        raise ValueError("가상 이미지가 손상됐습니다.")
    return {key: Image.frombytes("RGB",(336,470),pixels[i*n:(i+1)*n]) for i,key in enumerate(keys)}


def verify_dataset(student, rows, images):
    transform = student['page_tensor']
    cls = student['PagePairDataset']
    loader = student['make_loader']
    wide = Image.new('RGB', (80,40), (255,51,0))
    tall = Image.new('L', (20,80), 0)
    orig = (wide.size,wide.tobytes(),tall.size,tall.tobytes())
    snapshot = {k:sha256(v.tobytes()).digest() for k,v in images.items()}

    def check_image(im, x, y):
        t = transform(im)
        assert t.shape==(3,224,224) and t.dtype==torch.float32 and t.device.type=='cpu'
        assert not t.requires_grad
        target = torch.tensor(im.convert('RGB').getpixel((0,0)),dtype=torch.float32)/255
        want = torch.ones_like(t)
        want[:,y:224-y,x:224-x] = target[:,None,None]
        return torch.allclose(t,want,atol=1e-6)

    def expected(key):
        im = ImageOps.pad(images[key].convert('RGB'), (224,224), method=Image.Resampling.BILINEAR, color='white')
        return torch.tensor(np.array(im),dtype=torch.float32).permute(2,0,1)/255

    def item_order():
        ds = cls(rows.copy(),images)
        for i,(a,b,label,_) in enumerate(rows):
            item = ds[i]
            if not isinstance(item,tuple) or len(item)!=3:
                return False
            left,right,target = item
            if target.dtype!=torch.float32 or target.shape!=() or target.item()!=label:
                return False
            if not torch.allclose(left,expected(a)) or not torch.allclose(right,expected(b)):
                return False
        return True

    def no_key():
        try:
            cls(rows.copy(),{})[0]
        except KeyError:
            return True
        return False

    def order():
        batches = loader(cls(rows.copy(),images), 3)
        assert isinstance(batches,torch.utils.data.DataLoader) and batches.num_workers==0
        assert not batches.drop_last and isinstance(batches.sampler,torch.utils.data.SequentialSampler)
        actual = list(batches)
        if [len(t) for _,_,t in actual]!=[3,3,2]:
            return False
        for j,key in enumerate([0,1]):
            got = torch.cat([part[j] for part in actual])
            if not torch.allclose(got,torch.stack([expected(row[key]) for row in rows])):
                return False
        return torch.cat([part[2] for part in actual]).tolist()==[r[2] for r in rows]

    def one():
        a,b,t = next(iter(loader(cls(rows[:1],images),8)))
        return a.shape==b.shape==(1,3,224,224) and t.shape==(1,)

    def no_leak():
        changed = [(a,b,1-y,'ignored') for a,b,y,_ in rows]
        ds = cls(changed,images)
        return all(torch.allclose(ds[i][0],expected(a)) and torch.allclose(ds[i][1],expected(b))
                   for i,(a,b,_,_) in enumerate(changed))

    tests = [
        ("가로 RGB · 흰 여백과 채널 값",lambda: check_image(wide,0,56)),
        ("세로 흑백 · RGB와 중앙 정렬",lambda: check_image(tall,84,0)),
        ("Dataset 상속 및 길이",lambda: issubclass(cls,torch.utils.data.Dataset) and len(cls(rows.copy(),images))==8),
        ("빈 목록",lambda: len(cls([],images))==0),
        ("양쪽 이미지 순서와 스칼라 정답",item_order),
        ("이미지 누락 거부",no_key),
        ("정답 정보 변경 시 입력 불변",no_leak),
        ("3·3·2 배치 순서와 마지막 배치",order),
        ("한 쌍일 때 차원 유지",one),
        ("원본 보존",lambda: orig==(wide.size,wide.tobytes(),tall.size,tall.tobytes()) and
         snapshot=={k:sha256(v.tobytes()).digest() for k,v in images.items()}),
    ]
    passed, errors = [], []
    for name,test in tests:
        try:
            if test():
                passed.append(name)
            else:
                errors.append(name)
        except Exception as e:
            errors.append(f"{name} · {type(e).__name__} {str(e)[:100]}")
    print(f"검사 {len(passed)}/{len(tests)} 통과")
    if errors:
        raise AssertionError("2번을 수정하고 2번과 3번을 다시 실행하세요.\n"+"\n".join(errors))
    a,b,t = next(iter(loader(cls(rows.copy(),images),8)))
    assert a.shape==b.shape==(8,3,224,224) and t.shape==(8,)
    print("왼쪽",list(a.shape),"오른쪽",list(b.shape),"정답",list(t.shape))
    return passed, [list(x.shape) for x in (a,b,t)]


def run_dataset(src, rows, images, hashes):
    from IPython.display import FileLink, display
    if not src.is_file():
        raise FileNotFoundError("제출용 사본에서 1번과 2번을 먼저 실행하세요.")
    code = src.read_bytes()
    if any(line.lstrip().startswith(b'raise NotImplementedError') for line in code.splitlines()):
        print("2번 셀의 네 부분을 구현하고 2번과 3번을 다시 실행하세요.")
        return
    student = runpy.run_path(str(src))
    threads = torch.get_num_threads()
    try:
        torch.set_num_threads(1)
        tests, shapes = verify_dataset(student, rows, images)
    finally:
        torch.set_num_threads(threads)
    row = next(r for r in rows if r[3]=='same_type')
    show = Image.new('RGB',(456,224),'#14214b')
    for x,k in zip([0,232],row[:2]):
        array = student['page_tensor'](images[k]).permute(1,2,0).mul(255).round().byte().numpy()
        show.paste(Image.fromarray(array),(x,0))
    print("가상 서식 · 같은 종류의 다른 문서 · 입력 텐서 복원")
    display(show)
    digest = sha256(code).hexdigest()
    record = dict(stage='dataset-v1', source_sha256=digest, previous=hashes, tests=tests, shapes=shapes,
                  python=platform.python_version(), torch=str(torch.__version__), seed=14, synthetic=True)
    dest = src.parent / f"dataset-local-{digest[:8]}.zip"
    tmp = dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('data/page_dataset.py',code)
        z.writestr('validation.json',json.dumps(record,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None and z.read('data/page_dataset.py')==code
    tmp.replace(dest)
    print("이번 실행에서 나온 파일",dest)
    display(FileLink(dest.name))
