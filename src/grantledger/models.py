from dataclasses import dataclass, field, asdict
from typing import Optional

@dataclass
class Filing:
    filing_id: str
    ein: str
    name: str
    form_type: str
    tax_period_end: Optional[str]
    amended: bool = False
    grant_lines: int = 0
    grants_paid_cents: int = 0
    source: str = "irs_990_xml"
    source_batch: Optional[str] = None
    xml_sha256: Optional[str] = None

    @property
    def qualifies_as_funder(self) -> bool:
        """Conservative rule: a funder only when a filing shows grants paid > 0."""
        return self.grants_paid_cents > 0

    def to_dict(self):
        d = asdict(self)
        d["qualifies_as_funder"] = self.qualifies_as_funder
        d["grants_paid_cents_lines"] = self.grants_paid_cents
        return d

@dataclass
class Grant:
    funder_ein: str
    funder_name: str
    recipient_name_raw: Optional[str]
    amount_cents: int
    filing_id: str
    recipient_ein: Optional[str] = None
    recipient_city: Optional[str] = None
    recipient_state: Optional[str] = None
    purpose_text: Optional[str] = None
    tax_period_end: Optional[str] = None
    recipient_match_status: str = "unmatched"
    source: str = "irs_990_xml"
    source_batch: Optional[str] = None

    def to_dict(self):
        return asdict(self)
