"""Train and fine-tune both crop networks on synthetic renderings only."""
import argparse
import json
import random
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFilter
from torch.utils.data import DataLoader, TensorDataset
from models.finance_cells import FIELDS, encode, network
from tools.sample_forms import font

typeface = lru_cache(maxsize=32)(font)
DISTRACTORS = ('판매관리비','기타영업이익','수수료 이익','법인세','영업이익','금융수익',
               '당기순이익','비용','단위','십억원','그룹 연결손익계산서','이자비용')


def sample(task, tuned, rng):
    if task == 'kie':
        y = rng.randrange(4)
        text = FIELDS[y] if y else rng.choice(DISTRACTORS)
        if tuned and rng.random() < .25:
            text = ' '.join(text)
    else:
        y = rng.randrange(2)
        n = rng.randrange(100, 12000)
        text = (f'{n:,}' if y else rng.choice(('YoY', 'QoQ', '비율', '전년비', '3Q', '1H', 'FY', '증감률')))
        if tuned and not y:
            text = rng.choice((text, f'{n%4+1}Q{n%100:02}', f'FY{n%100:02}', f'{n%50}.{n%10}%', '누적', '전기'))
        if tuned and y and rng.random() < .25:
            text = str(n % 900 + 100)
    size = rng.randint(19,31) if tuned else rng.randint(28,31)
    f = typeface(size, bool(rng.randrange(2)) if tuned else False)
    color = rng.randrange(0,115) if tuned else 12
    im = Image.new('L',(450,60),rng.randint(235,255) if tuned else 255)
    ImageDraw.Draw(im).text((4,2), text, font=f, fill=color, stroke_width=int(tuned and rng.random()<.12))
    if tuned:
        small = rng.uniform(.55,1.05)
        im = im.resize((int(450*small),int(60*small))).filter(ImageFilter.GaussianBlur(rng.uniform(0,.65)))
    return encode(np.asarray(im)), y


def train(out):
    torch.set_num_threads(2)
    torch.manual_seed(2301)
    rng = random.Random(2301)
    out.mkdir(exist_ok=True, parents=True)
    log = {}
    for task in ('layout','kie'):
        for phase, n, epochs, lr in [('base',512,5,.003),('tuned',1600,6,.0015)]:
            model = network(task)
            if phase == 'tuned':
                model.load_state_dict(torch.load(out/f'{task}-base.pt',weights_only=True))
            opt = torch.optim.AdamW(model.parameters(), lr=lr)
            x, y = zip(*(sample(task, phase=='tuned', rng) for _ in range(n)))
            ds = TensorDataset(torch.from_numpy(np.stack(x)),torch.tensor(y))
            batches = DataLoader(ds, batch_size=32, shuffle=True)
            history = []
            for _ in range(epochs):
                total = 0.
                for pixels, labels in batches:
                    opt.zero_grad(set_to_none=True)
                    loss = torch.nn.functional.cross_entropy(model(pixels),labels)
                    if not torch.isfinite(loss):
                        raise ValueError('non-finite loss')
                    loss.backward()
                    opt.step()
                    total += float(loss.detach())*len(labels)
                history.append(round(total/n,5))
            name = f'{task}-{phase}'
            torch.save(model.state_dict(),out/(name+'.pt'))
            log[name] = dict(n=n,lr=lr,training_cross_entropy=history)
            print(name,history,flush=True)
    (out/'train.json').write_text(json.dumps(log,indent=2)+'\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    train(p.parse_args().out)
