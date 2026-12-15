import pytest

from serving.financial_lookup import (URLS, business_id, check_entity, check_terms, lookup,
                                      sandbox_product)
from tools.financial_probe import run


def test_public_only_and_timeout(monkeypatch):
    def fail(*args):
        raise TimeoutError
    monkeypatch.setattr('urllib.request.OpenerDirector.open', lambda *a, **kw: fail())
    with pytest.raises(KeyError):
        lookup('https://example.org/')
    result = run()
    assert not result['eligible_for_registration'] and result['writes'] == 0
    assert all(x['error'] == 'unavailable' and x['method']=='GET' for x in result['requests'])
    assert not any(v.endswith('review_only') for v in result['companies'].values())
    assert result['sandbox_catalogue'] == 'unverified'


def test_typed_business_numbers_and_status():
    entity = dict(status='ACTIVE', registeredAt={'id':'RA000657'}, registeredAs='000-00-00000',
                  legalName={'name':'주식회사 예시'}, jurisdiction='KR', category='GENERAL')
    a = dict(lei='x', entity=entity, registration={'status':'ISSUED'})
    p = dict(data=dict(id='x', type='lei-records', attributes=a))
    def check(name='(주)예시', number='0000000000'):
        return check_entity(p, 'x', name, number)
    assert check() == 'match_review_only'
    assert check('주식회사 예시2') == 'name_conflict'
    assert check('예시') == 'name_conflict'
    assert check(number='0000000001') == 'number_conflict'
    assert check(number='123456') == 'missing_or_invalid'
    assert business_id('００００００００００') is None
    assert business_id('000-0000000') is None
    a['lei'] = 'y'
    assert check() == 'unexpected_record'
    a['lei'] = 'x'
    entity['registeredAt']['id'] = 'RA000419'
    assert check() == 'wrong_authority'
    a['registration']['status'] = 'LAPSED'
    assert check() == 'status_review'


def test_no_unique_tier_or_wrong_unit():
    tier = dict(MinTermPeriod='Month', MaxTermPeriod='Month', TierValueMinimum='5000',
                TierValueMaximum='5000', TierValueMinTerm=12, TierValueMaxTerm=12)
    tiers = [tier]
    state = dict(MarketingState='Regular', FeaturesAndBenefits={
        'FeatureBenefitItem':[dict(Name='Currency', Textual='GBP')]},
        LoanInterest={'LoanInterestTierBandSet':[dict(LoanInterestTierBand=tiers)]})
    p = dict(data=[dict(Brand=[dict(BrandName='NatWest', SMELoan=[
        dict(Identification='TF-BL-001', SMELoanMarketingState=[state])])])])
    assert check_terms(p,'GBP',5000,12) == 'tier_review_only'
    assert check_terms(p,'KRW',5000,12) == 'currency_review'
    assert check_terms(p,'GBP',5001,12) == 'no_unique_tier'
    assert check_terms(p,'GBP',True,12) == 'missing_or_invalid'
    tiers.append(tier)
    assert check_terms(p,'GBP',5000,12) == 'no_unique_tier'
    tier['MinTermPeriod'] = 'Year'
    assert check_terms(p,'GBP',5000,12) == 'unverified'


def test_catalogue_must_match_one_detail():
    product = dict(bank_id='gh.29.uk', product_code=URLS['mortgage'].split('/')[-1], name='A')
    data = dict(products=[product])
    assert sandbox_product(data,product) == 'consistent_review_only'
    assert sandbox_product(data,dict(product,name='B')) == 'unverified'
    data['products'].append(product)
    assert sandbox_product(data,product) == 'unverified'


def test_nts_offline_only(monkeypatch):
    from tools.nts_public_status import PUBLIC, probe, statuses
    rows = [dict(b_no=v,b_stt_cd=c) for v,c in zip(PUBLIC.values(),['01','03'])]
    reply = dict(status_code='OK', data=rows[::-1], request_cnt=2)
    assert statuses(reply) == {'bank_notice':'active_review_only','issuer_notice':'closed'}
    with pytest.raises(ValueError):
        statuses(dict(reply, data=rows[:1]*2))
    assert probe('') == {'error':'missing_key'}

    def unavailable(self, req, **kwargs):
        assert req.get_method()=='POST'
        raise TimeoutError(req.full_url)
    monkeypatch.setattr('urllib.request.OpenerDirector.open', unavailable)
    assert probe('fictional-test-key') == {'error':'unverified'}
