"""Paired margin intervention fixed before scoring. No labels used for preprocessing."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import cv2
import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont


def normalize(gray):
    # Preserve all ink. Abstain from cropping if the mark touches the edge.
    _, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_OTSU | cv2.THRESH_BINARY_INV)
    x, y, w, h = cv2.boundingRect(mask)
    if h < 6 or h >= .60*len(gray) or min(x,y) < 1 or y+h >= len(gray) or x+w >= gray.shape[1]:
        return gray
    return np.pad(gray[y:y+h, x:x+w], max(1, round(h*.12)),
                  constant_values=int(np.percentile(gray, 95)))


def compare(read, forward, pairs):
    stats = Counter()
    for gray, label in pairs:
        alt = normalize(gray)
        stats['n'] += 1
        stats['recropped'] += int(alt is not gray)
        a, views = read(forward, gray)
        b, more = read(forward, alt) if alt is not gray else (a, views)
        for name, text, calls in [('before', a, views), ('after', b, more)]:
            stats[name + ('_correct' if text == label else '_wrong' if text else '_hold')] += 1
            stats[name+'_third'] += int(len(calls)==3)
        stats['gain'] += int(a != label == b)
        stats['loss'] += int(a == label != b)
        stats['changed'] += int(a != b)
    return stats


def fixtures():
    used = set()
    for seed in (411,412,413):
        rng = np.random.default_rng(seed)
        font = ImageFont.truetype(['DejaVuSans.ttf','DejaVuSerif.ttf','DejaVuSansMono.ttf'][seed-411], 32)
        for _ in range(100):
            while True:
                s = ''.join(map(str,rng.integers(10,size=int(rng.integers(2,9)))))
                if s not in used and int(sha256(('print37/'+s).encode()).hexdigest(),16)%10 == 9:
                    used.add(s)
                    break
            x,y,r,b = font.getbbox(s)
            page = Image.new('L',(r-x+8,b-y+8),245)
            ImageDraw.Draw(page).text((4-x,4-y),s,font=font,fill=25)
            a = np.asarray(page)
            wide = np.pad(a, round(len(a)*.6), constant_values=245)
            line = wide.copy()
            line[3:5,:] = 20
            yield seed,s,dict(normal=a,wide=wide,blur=cv2.GaussianBlur(wide,(7,7),1.5),ruling=line)


@torch.inference_mode()
def main():
    from experiments.credit40.vit40 import StripViT
    from serving.digits41 import read, cpu_model
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    net = StripViT()
    net.load_state_dict(torch.load(Path(__file__).with_name('credit40')/'strip.pt',
                                   map_location='cpu',weights_only=True))
    net.eval()
    sets = list(fixtures())
    report = {}
    for name,forward in [('vit',lambda x:net(torch.from_numpy(x)).numpy()),
                         ('cnn',cpu_model('models/synthetic-digits.onnx',fixture=True))]:
        report[name] = {}
        for key in sets[0][2]:
            runs = [compare(read,forward,((d[key],s) for k,s,d in sets if k==seed))
                    for seed in (411,412,413)]
            report[name][key] = dict(by_seed=runs,total=sum(runs, Counter()))
    print(json.dumps(report, indent=2,sort_keys=True))


if __name__ == '__main__':
    main()
