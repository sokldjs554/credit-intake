"""One visual second opinion per uncertain original packet. No passing authority."""
from time import perf_counter
PROMPT=("These are two consecutive Korean PDF pages in reading order. Is page 2 the first page of a separate form? "
        "An internal heading, continuation of clauses or second page of a consent form is not a new form. "
        "Use the form number, title and footer. Return only START, CONTINUE, or UNKNOWN.")
def select(rows):
    picks={}
    for x in sorted(rows,key=lambda e:e['rank']):
        if x['score']>=.20:
            picks.setdefault(x['packet'],x['right'])
    return picks

def pair(pdf,right):
    import fitz
    from PIL import Image
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        if not 2<=right<=len(doc):raise ValueError('pair')
        output=[]
        for i in [right-2,right-1]:
            page=doc[i]
            pix=page.get_pixmap(matrix=fitz.Matrix(1.25,1.25),colorspace=fitz.csRGB)
            im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
            output.append(im.resize((336,476),Image.Resampling.LANCZOS))
        return output

def infer(model,processor,images,device='cpu'):
    import torch
    start=perf_counter()
    msg=[dict(role='user',content=[dict(type='image'),dict(type='image'),dict(type='text',text=PROMPT)])]
    text=processor.apply_chat_template(msg,tokenize=False,add_generation_prompt=True)
    data=processor(text=[text],images=images,return_tensors='pt').to(device)
    with torch.inference_mode():
        out=model.generate(**data,max_new_tokens=5,do_sample=False)
    answer=processor.decode(out[0,data.input_ids.size(1):],skip_special_tokens=True).strip()
    return dict(answer=answer if answer in ('START','CONTINUE') else 'UNKNOWN',
                ms=round((perf_counter()-start)*1000,3))

def rerank(rows,votes):
    if select(rows).keys()!=votes.keys():raise ValueError('missing or surplus VLM result')
    def boost(x):
        v=votes.get(x['packet'])
        if not v or v['right']!=x['right']:return 0.
        if v['answer']=='UNKNOWN':return .15
        if v['answer'] not in ('START','CONTINUE'):raise ValueError('label')
        return .35 if (v['answer']=='START')!=bool(x['split']) else 0.
    for k,right in select(rows).items():
        if votes[k]['right']!=right:raise ValueError('alignment')
    return sorted(rows,key=lambda x:(-x['score']-boost(x),x['rank']))
