"""Recheck the submitted Dataset against the images embedded in notebook 03."""
import ast
from hashlib import sha256
from pathlib import Path
import json
import platform

import torch
from PIL import Image
from data import page_dataset as student
from data import pairs, sampling
from tools.checks import fixtures
from tools.check_dataset import unpack, verify_dataset

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT/'records/03'


def image_payload():
    notebook = json.loads((ROOT/'notebooks/03-page-dataset.ipynb').read_text())
    tree = ast.parse(''.join(notebook['cells'][-1]['source']))
    assignments = [node.value for node in tree.body if isinstance(node, ast.Assign)
                   and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name)
                   and node.value.func.id == 'unpack']
    assert len(assignments) == 1
    return tuple(ast.literal_eval(a) for a in assignments[0].args)


def main():
    report = json.loads((RECORD/'submission.json').read_text())
    files = dict(report['previous'], **{'page_dataset.py':report['source_sha256']})
    assert set(files)=={'pairs.py','sampling.py','page_dataset.py'}
    for name,digest in files.items():
        assert sha256((ROOT/'data'/name).read_bytes()).hexdigest()==digest
    torch.set_num_threads(1)
    keys, compressed = image_payload()
    images = unpack(keys,compressed)
    raw = [p for group in fixtures() for p in pairs.make_pairs(group)]
    rows = sampling.sample_batch(sampling.unique_train(raw),8,report['seed'])
    tests,shapes = verify_dataset(vars(student),rows,images)
    assert tests==report['tests'] and shapes==report['shapes']
    groups = list(student.make_loader(student.PagePairDataset(rows,images),3))
    sizes = [len(t) for _,_,t in groups]
    assert sizes == [3,3,2]
    expected = {key:student.page_tensor(im) for key,im in images.items()}
    assert set(expected)=={k for p in raw for k in p[:2]}
    seen = 0
    lengths = []
    for a,b,t in student.make_loader(student.PagePairDataset(raw,images), 43):
        for left,right,target in zip(a,b,t):
            l,r,y,_ = raw[seen]
            assert torch.equal(left,expected[l]) and torch.equal(right,expected[r])
            assert target.item()==y
            seen += 1
        lengths.append(len(t))
    assert lengths==[43,43,43,1] and seen==len(raw)==130
    for mode in ['L','RGB','RGBA','1','CMYK']:
        for size in [(7,9),(1,1),(901,241),(151,469)]:
            im=Image.new(mode,size)
            transformed=student.page_tensor(im)
            assert transformed.shape==(3,224,224) and transformed.dtype==torch.float32
            assert 0<=transformed.min()<=transformed.max()<=1
    record = dict(python=platform.python_version(),torch=str(torch.__version__),hashes=files,
                  synthetic=True, images=len(images), submission_batch_sizes=sizes,
                  full_batch_sizes=lengths, checked_pairs=seen, mode_size_checks=20,
                  tests=tests,shapes=shapes, asset_sha256=sha256(compressed.encode()).hexdigest())
    print(record)
    (RECORD/'recheck.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':
    main()
