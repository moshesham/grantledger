import json
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from grantledger.store import Store
from grantledger.search import search
from grantledger.parse import parse_990pf

SAMPLE = os.path.join(os.path.dirname(__file__), "..", "data", "prototype-output.json")

def loaded(tmp_path):
    store = Store(str(tmp_path / "t.db"))
    store.load_sample_json(SAMPLE)
    return store

def test_sample_stats(tmp_path):
    s = loaded(tmp_path).stats()
    assert s["filings"] == 12
    assert s["funders"] == 9
    assert s["grants"] == 125
    assert s["total_cents"] == 103108000

def test_conservative_rule(tmp_path):
    store = loaded(tmp_path)
    funders = search(store, "", funders_only=True)
    assert len(funders) == 9
    assert all(f["qualifies_as_funder"] for f in funders)
    everyone = search(store, "", funders_only=False)
    assert len(everyone) == 12

def test_search_by_recipient_city(tmp_path):
    store = loaded(tmp_path)
    hits = search(store, "baltimore", funders_only=True)
    assert hits and "BIC" in hits[0]["name"].upper()

def test_parse_990pf():
    xml = b"""<?xml version="1.0"?>
    <Return xmlns="http://www.irs.gov/efile"><ReturnHeader>
    <TaxPeriodEndDt>2024-12-31</TaxPeriodEndDt>
    <Filer><EIN>123456789</EIN><BusinessName>
    <BusinessNameLine1Txt>TEST FOUNDATION</BusinessNameLine1Txt>
    </BusinessName></Filer></ReturnHeader><ReturnData><IRS990PF>
    <GrantOrContributionPdDurYrGrp>
      <RecipientBusinessName><BusinessNameLine1Txt>GOOD CAUSE INC</BusinessNameLine1Txt></RecipientBusinessName>
      <RecipientUSAddress><CityNm>MODIIN</CityNm><StateAbbreviationCd>IL</StateAbbreviationCd></RecipientUSAddress>
      <GrantOrContributionPurposeTxt>GENERAL SUPPORT</GrantOrContributionPurposeTxt>
      <Amt>5000</Amt>
    </GrantOrContributionPdDurYrGrp>
    </IRS990PF></ReturnData></Return>"""
    filing, grants, quarantine = parse_990pf(xml, "obj1", "batch1")
    assert filing.qualifies_as_funder
    assert filing.grants_paid_cents == 500000
    assert grants[0].recipient_name_raw == "GOOD CAUSE INC"
    assert grants[0].recipient_match_status == "unmatched"
    assert quarantine == []
