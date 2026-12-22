"""Perturb copies of OCR evidence, never the source PDFs or scoring labels."""
from copy import deepcopy
from proof44 import enforce


def lines(result):
    return [r for doc in result['docs'] for r in doc['rows'] if r['slot']=='기업번호']


def rewrite(row, new):
    row.update(value=new, digit_views=[new]*2)
    row['crosscheck'].update(previous=new, candidate=new, views=[new]*2)


def controls(result):
    original = result['adapted']['fields']['number']
    other = str((int(original[0])+1)%10) + original[1:]
    checks = {}
    for name in ('one_conflict','empty','wrong_page','wrong_label','base_split','cnn_split',
                 'changed_payload','old_revision','missing_number','duplicate_number','prior_hold',
                 'fake_quarantine','same_error_all'):
        x = deepcopy(result)
        r = lines(x)[1]
        d = x['adapted']
        if name=='one_conflict':
            rewrite(r,other)
        elif name=='empty':
            r['value']=''
        elif name=='wrong_page':
            r['page']=lines(x)[0]['page']
        elif name=='wrong_label':
            r['label']='계좌번호'
        elif name=='base_split':
            r['digit_views'][1]=other
        elif name=='cnn_split':
            r['crosscheck']['views']=[original,other]
        elif name=='changed_payload':
            d['fields']['number']=other
        elif name=='old_revision':
            d['revision']=2
        elif name=='missing_number':
            r['slot']=''
        elif name=='duplicate_number':
            doc=next(v for v in x['docs'] if r in v['rows'])
            doc['rows'].append(deepcopy(r))
        elif name=='prior_hold':
            d.update(state='needs_review',issues=['field:request'])
        elif name=='fake_quarantine':
            x['quarantine']=dict(page=r['page'],reason='test')
            d['revision']=2
        else:
            for row in lines(x):
                rewrite(row,other)
            d['fields']['number']=other
        proof=enforce(x)
        if name=='same_error_all':
            blind=proof['eligible']
        else:
            checks[name]=not proof['eligible'] and d['state']=='needs_review' and not d['fields']
    return dict(blocked=checks, common_error_undetected=blind)
