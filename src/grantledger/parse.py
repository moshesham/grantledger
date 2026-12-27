"""Parse IRS Form 990-PF XML returns into GrantLedger gold records."""
import hashlib
import xml.etree.ElementTree as ET
from .models import Filing, Grant

NS = {"e": "http://www.irs.gov/efile"}

def _txt(el, path):
    x = el.find(path, NS)
    return x.text.strip() if x is not None and x.text else None

def _money_cents(s):
    try:
        return int(round(float(s) * 100)) if s not in (None, "") else None
    except (TypeError, ValueError):
        return None

def parse_990pf(raw_xml: bytes, filing_id: str, source_batch=None,
                fallback_ein=None, fallback_name=None):
    """Return (Filing, [Grant], [quarantine dicts])."""
    root = ET.fromstring(raw_xml)
    ein = _txt(root, ".//e:Filer/e:EIN") or fallback_ein
    name = (_txt(root, ".//e:Filer/e:BusinessName/e:BusinessNameLine1Txt")
            or fallback_name)
    period_end = _txt(root, ".//e:TaxPeriodEndDt")
    amended = _txt(root, ".//e:AmendedReturnInd") in ("true", "1", "X")
    grants, quarantine = [], []
    for g in root.findall(".//e:GrantOrContributionPdDurYrGrp", NS):
        recip = (_txt(g, "e:RecipientBusinessName/e:BusinessNameLine1Txt")
                 or _txt(g, "e:RecipientPersonNm"))
        amt = _money_cents(_txt(g, "e:Amt"))
        if amt is None or amt < 0:
            quarantine.append({"filing_id": filing_id,
                               "rule": "grant_amount_invalid",
                               "recipient": recip})
            continue
        grants.append(Grant(
            funder_ein=ein, funder_name=name, recipient_name_raw=recip,
            amount_cents=amt, filing_id=filing_id,
            recipient_city=_txt(g, "e:RecipientUSAddress/e:CityNm"),
            recipient_state=_txt(g, "e:RecipientUSAddress/e:StateAbbreviationCd"),
            purpose_text=_txt(g, "e:GrantOrContributionPurposeTxt"),
            tax_period_end=period_end, source_batch=source_batch))
    filing = Filing(
        filing_id=filing_id, ein=ein, name=name, form_type="990PF",
        tax_period_end=period_end, amended=amended,
        grant_lines=len(grants),
        grants_paid_cents=sum(g.amount_cents for g in grants),
        source_batch=source_batch,
        xml_sha256=hashlib.sha256(raw_xml).hexdigest()[:16])
    return filing, grants, quarantine
