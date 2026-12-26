"""Content-only corroboration. A changed proposal must stay under review."""
import re
import unicodedata

SERIAL = re.compile(r'(?:별지|서식|붙임|별첨|양식)제?([0-9]{1,2})(?![0-9])')
LEGAL = re.compile('개인정보.{0,10}동의서')
LIST = re.compile('^개인정보.{0,10}(?:동의자|동의인|서명자)(?:명단|목록)')
RECIPIENT = re.compile('^개인정보제[삼3]자제공대상[0-9]')
TITLE = re.compile(r'(?:APPLICATIONFORM|REQUESTFORM|CERTIFICATEOF|REGISTRATIONFORM|CONSENTFORM)')


def normalize(text):
    return re.sub('[^가-힣A-Z0-9]','',unicodedata.normalize('NFKC',text[:190]).upper())


def evidence(left, right):
    a,b=normalize(left),normalize(right)
    serial_a,serial_b=SERIAL.search(a[:50]),SERIAL.search(b[:50])
    restart=serial_a and serial_b and serial_a[1]!=serial_b[1]
    if not a or not b:
        return 'empty'
    if not serial_b:
        if LIST.match(b) and re.match('^개인정보.{0,6}제공대상[0-9]',a):
            return 'consent_attachment'
        section=re.match('^[A-Z]{0,16}[0-9]제[3삼]자제공에관한사항',b)
        if LEGAL.search(a[:60]) and section:
            return 'consent_attachment'
        if (LEGAL.search(a[:60]) or RECIPIENT.match(a)) and (RECIPIENT.match(b) or LIST.match(b)):
            return 'consent_attachment'
        # The second part of an explicitly compound title, not a shared suffix.
        m=re.match(r'(?:서식|별지|붙임)제?[0-9]+.{2,18}서(?:및|와|과)(.{3,15}?(?:서약서|동의서|확약서|확인서))',a)
        if m and len(m[1])>=6 and b.startswith(m[1]):
            return 'compound_title'
        if re.match('^[0-9]{0,2}(?:이내에|하여야하며|경우에는|따라서는)',b):
            return 'running_sentence'
        if re.match('^제[0-9]{1,3}조',b) and ('약정' in a or re.match('^제[0-9]{1,3}조',a)):
            return 'running_clause'
    if restart:
        return 'serial_restart'
    if TITLE.search(b[:145]) and not TITLE.search(a[:145]):
        return 'bilingual_title'
    if re.search('시행규칙별지제?[0-9]+호(?:의[0-9]+)?서식',b[:60]):
        return 'legal_form'
    if re.match('^자기소개서및.{2,10}계획서성명',b) or re.match('^(?:WWW[A-Z]+COKR)?[A-Z]{3,15}본인확인서',b):
        return 'named_form'
    return 'none'


def decide(x, source, page, reason):
    before=x['split']
    if not x['blocked']:
        return before
    if before and not page['reverse'] and source in ('running_clause','running_sentence','compound_title','consent_attachment'):
        return 0
    if not before and not page['reverse'] and not page['section']:
        if source in ('bilingual_title','serial_restart') and reason=='unresolved_serial':
            return 1
        if source in ('legal_form','named_form') and x['risk']>=.4:
            return 1
    return before


def policy(rows, batch):
    lookup={b['packet']:b for b in batch}
    if len(lookup)!=len(batch) or sum(len(b['safe']) for b in batch)!=len(rows):
        raise ValueError('packet count')
    result=[]
    for x in rows:
        r=lookup[x['packet']]
        i=x['right']-2
        src=r['evidence'][i]
        y=decide(x,src,r['signs'][i+1],r['safe'][i]['reason'])
        change=y!=x['split']
        # Independent threshold. Do not silently unflag corrected, uncertain or empty reads.
        keep=x['blocked'] and (x['shortlist'] or change or x['risk']>=.20 or
             x['signal']!='none' or src=='empty' or r['signs'][i+1]['sparse'])
        result.append(dict(packet=x['packet'],right=x['right'],before=x['split'],after=y,
                           evidence=src,risk=x['risk'],rank=x['rank'],changed=change,
                           old_review=x['blocked'],priority=x['shortlist'],review=bool(keep),
                           automatic_registration=False))
    return result
