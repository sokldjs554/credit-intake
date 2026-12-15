"""Fixed public company data, dummy term scenarios, OBP catalogue reads only."""
from datetime import datetime, timezone
import json

from serving.financial_lookup import URLS, check_entity, check_terms, lookup, sandbox_product


def run(fetch=lookup):
    result = dict(utc=datetime.now(timezone.utc).isoformat(), eligible_for_registration=False,
                  writes=0, requests=[], companies={}, cases={})
    values = {}
    for key in URLS:
        data, audit = fetch(key)
        if key in ('kakao', 'samsung', 'woori', 'kodit'):
            try:
                a = data['data']['attributes']
                audit.update(asof=data['meta']['goldenCopy']['publishDate'],
                             authority=a['entity']['registeredAt']['id'],
                             registration=a['registration']['status'], entity=a['entity']['status'])
            except (KeyError, TypeError):
                audit['error'] = audit.get('error') or 'schema'
                data = None
        if key == 'sme' and isinstance(data, dict) and isinstance(data.get('meta'), dict):
            audit['asof'] = data['meta'].get('LastUpdated')
        values[key] = data
        result['requests'].append(audit)
    # Corporate identifiers copied from the two companies' public footer notices.
    # Other cases intentionally use a different company or missing information.
    for key, label, name, number in [
            ('kakao', 'bank_notice', '(주)카카오뱅크', '375-88-00197'),
            ('samsung', 'issuer_notice', '삼성전자 주식회사', '124-81-00998'),
            ('kakao', 'swapped_number', '(주)카카오뱅크', '124-81-00998'),
            ('kakao', 'swapped_name', '삼성전자 주식회사', '375-88-00197'),
            ('kakao', 'old_demo_id', '(주)카카오뱅크', '831207'),
            ('woori', 'other_register', '(주)우리은행', '375-88-00197'),
            ('kodit', 'renewal_check', '신용보증기금', '375-88-00197')]:
        result['companies'][label] = check_entity(values[key], URLS[key].split('/')[-1], name, number)
    for label, curr, amount, term in [('listed', 'GBP', 5000, 12), ('gap', 'GBP', 5001, 12),
                                      ('currency', 'KRW', 5000, 12), ('missing', 'GBP', 5000, None)]:
        result['cases'][label] = check_terms(values['sme'], curr, amount, term)
    result['sandbox_catalogue'] = sandbox_product(values['products'], values['mortgage'])
    return result


if __name__ == '__main__':
    print(json.dumps(run(), indent=2))
