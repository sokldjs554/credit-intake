"""Read-only company and product evidence. No credentials, document uploads or dispatch."""
from decimal import Decimal, InvalidOperation
import hashlib
from http.client import HTTPException
import json
import re
from time import perf_counter
import unicodedata
import urllib.error
import urllib.request

from extract.company_pair import normalize

LEI = 'https://api.gleif.org/api/v1/lei-records/'
PRODUCTS = 'https://apisandbox.openbankproject.com/obp/v5.1.0/banks/gh.29.uk/products'
URLS = {
    'kakao': LEI+'988400VAVCFSK6VF9Q87',
    'samsung': LEI+'9884007ER46L6N7EI764',
    'woori': LEI+'549300VUVMRL6RE7R376',
    'kodit': LEI+'9884001XL6IT2Z91ZA14',
    'sme': 'https://openapi.natwest.com/open-banking/v2.2/unsecured-sme-loans',
    'products': PRODUCTS,
    'mortgage': PRODUCTS+'/e591-M35',
    'missing': PRODUCTS+'/EXAMPLE-MISSING-27',
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def lookup(key):
    """Only fixed public records. No user or OCR strings can enter a request."""
    url = URLS[key]
    t = perf_counter()
    audit = dict(key=key, method='GET', http=None, error=None)
    payload = None
    try:
        with urllib.request.build_opener(NoRedirect).open(url, timeout=12) as res:
            audit['http'] = res.status
            body = res.read(1_000_001)
            if len(body) > 1_000_000 or res.status != 200:
                raise ValueError
            audit['sha256'] = hashlib.sha256(body).hexdigest()
            data = json.loads(body)
            if not isinstance(data, dict):
                raise ValueError
            payload = data
    except urllib.error.HTTPError as e:
        audit.update(http=e.code, error='http_error')
        with e:
            if key == 'missing' and e.code == 404 and b'OBP-30011:' in e.read(1024):
                audit['error'] = 'OBP-30011'
    except (OSError, HTTPException):
        audit['error'] = 'unavailable'
    except ValueError:
        audit['error'] = 'invalid_response'
    audit['ms'] = round(1000*(perf_counter()-t), 2)
    return payload, audit


def corporate_name(value):
    name = normalize('상호', value)
    if not name:
        return None
    name = unicodedata.normalize('NFC', name)
    return re.sub(r'^(?:㈜|\(주\))|(?:㈜|\(주\))$', '주식회사', name)


def business_id(value):
    if isinstance(value, str) and re.fullmatch(r'[0-9]{10}|[0-9]{3}-[0-9]{2}-[0-9]{5}', value):
        return value.replace('-', '')
    return None


def check_entity(payload, lei, name, number):
    """Return a review reason only. LEI renewal and company status are distinct."""
    if not corporate_name(name) or not business_id(number):
        return 'missing_or_invalid'
    try:
        row = payload['data']
        a = row['attributes']
        e = a['entity']
        if row['type'] != 'lei-records' or row['id'] != lei or a['lei'] != lei:
            return 'unexpected_record'
        if e['jurisdiction'] != 'KR' or e['category'] != 'GENERAL':
            return 'out_of_scope'
        if a['registration']['status'] != 'ISSUED' or e['status'] != 'ACTIVE':
            return 'status_review'
        if e['registeredAt']['id'] != 'RA000657':
            return 'wrong_authority'
        legal, brn = corporate_name(e['legalName']['name']), business_id(e['registeredAs'])
        if not legal or not brn:
            return 'unverified'
        if brn != business_id(number):
            return 'number_conflict'
        if legal != corporate_name(name):
            return 'name_conflict'
        return 'match_review_only'
    except (KeyError, TypeError):
        return 'unverified'


def check_terms(payload, currency, amount, months):
    """Exact correspondence to a UK published interest tier, never credit eligibility."""
    if type(amount) is not int or type(months) is not int or min(amount, months) <= 0:
        return 'missing_or_invalid'
    try:
        states = [s for d in payload['data'] for b in d['Brand'] if b['BrandName'] == 'NatWest'
                  for loan in b['SMELoan'] if loan['Identification'] == 'TF-BL-001'
                  for s in loan['SMELoanMarketingState'] if s['MarketingState'] == 'Regular']
        state, = states
        unit, = [x['Textual'] for x in state['FeaturesAndBenefits']['FeatureBenefitItem']
                 if x['Name'] == 'Currency']
        if unit != 'GBP' or currency != unit:
            return 'currency_review'
        hits = 0
        for group in state['LoanInterest']['LoanInterestTierBandSet']:
            for b in group['LoanInterestTierBand']:
                if b['MinTermPeriod'] != 'Month' or b['MaxTermPeriod'] != 'Month':
                    return 'unverified'
                if (Decimal(b['TierValueMinimum']) <= amount <= Decimal(b['TierValueMaximum'])
                        and b['TierValueMinTerm'] <= months <= b['TierValueMaxTerm']):
                    hits += 1
        return 'tier_review_only' if hits == 1 else 'no_unique_tier'
    except (KeyError, ValueError, TypeError, InvalidOperation):
        return 'unverified'


def sandbox_product(catalogue, detail):
    try:
        fields = ('bank_id', 'product_code', 'name')
        code = URLS['mortgage'].rsplit('/', 1)[1]
        item, = [x for x in catalogue['products'] if x['product_code'] == code]
        if (item['bank_id'] == 'gh.29.uk' and item['name']
                and all(item[k] == detail[k] for k in fields)):
            return 'consistent_review_only'
    except (KeyError, TypeError, ValueError):
        pass
    return 'unverified'
