"""Optional authenticated, read-only NTS probe. Only two public corporate identifiers."""
import getpass
from http.client import HTTPException
import json
import sys
from urllib.parse import urlencode
from urllib.request import build_opener, Request

from serving.financial_lookup import NoRedirect

ENDPOINT = 'https://api.odcloud.kr/api/nts-businessman/v1/status'
PUBLIC = {'bank_notice': '3758800197', 'issuer_notice': '1248100998'}


def statuses(doc):
    rows = doc['data']
    if (doc['status_code'] != 'OK' or doc['request_cnt'] != len(PUBLIC)
            or len(rows) != len(PUBLIC) or {r['b_no'] for r in rows} != set(PUBLIC.values())):
        raise ValueError('response mismatch')
    codes = {r['b_no']:r['b_stt_cd'] for r in rows}
    labels = {'01':'active_review_only','02':'suspended','03':'closed'}
    return {name:labels.get(codes[num], 'unverified') for name,num in PUBLIC.items()}


def probe(key):
    if not key.strip():
        return {'error':'missing_key'}
    # The provider specifies POST with serviceKey in the query. Never print the URL.
    query = urlencode({'serviceKey':key.strip(),'returnType':'JSON'})
    request = Request(ENDPOINT+'?'+query, method='POST',
                      data=json.dumps({'b_no':list(PUBLIC.values())}).encode(),
                      headers={'Content-Type':'application/json'})
    try:
        with build_opener(NoRedirect).open(request, timeout=12) as res:
            if res.status != 200:
                raise ValueError
            return statuses(json.loads(res.read(65536)))
    except (OSError, HTTPException, KeyError, TypeError, ValueError):
        return {'error':'unverified'}


if __name__ == '__main__':
    if not sys.stdin.isatty():
        sys.exit('Interactive private terminal required')
    result = probe(getpass.getpass('data.go.kr decoding key (two public companies): '))
    print(json.dumps(dict(eligible_for_registration=False, status=result)))
