"""Attach three fictional unsupported forms to the stage 7 frozen page features."""
from pathlib import Path
from hashlib import sha256
import sys, json
from PIL import ImageDraw
import torch
from tools.recheck_packet import ROOT, frozen, network, normalized
from tools.sample_forms import render,font

def unsupported_pages():
    pages=[]
    titles=['물품 견적서','회의 참석 확인서','시설 점검표']
    for title in titles:
        im=render('business','가상 연습산업',1,1)
        d=ImageDraw.Draw(im)
        d.rectangle((12,50,332,418),'white')
        d.text((18,57),title,font=font(24,True),fill='#141d36')
        d.text((18,112),'업무 참고용 예시',font=font(13),fill='#2448aa')
        for n in range(7):
            d.line((18,153+32*n,318,153+32*n),'#c5cede')
            d.text((22,157+32*n),f'항목 {n+1}     {title} 연습 자료',font=font(12),fill='#16213c')
        pages.append(im)
    return titles,pages

def main(cache):
    torch.set_num_threads(2)
    enc,_=network(cache,frozen()[0])
    titles,pages=unsupported_pages()
    with torch.no_grad():
        arr=enc(normalized(pages,range(len(pages)))).numpy().astype('<f4')
    data=arr.tobytes()
    folder=ROOT/'records/12'
    (folder/'unknown.f32').write_bytes(data)
    (folder/'unknown.json').write_text(json.dumps(dict(titles=titles,sha256=sha256(data).hexdigest(),
        pixels=[sha256(p.tobytes()).hexdigest() for p in pages]),ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':
    main(Path(sys.argv[1]))
