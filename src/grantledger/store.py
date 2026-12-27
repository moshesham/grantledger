"""SQLite gold store. Raw provenance rides on every row."""
import json
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS filing (
  filing_id TEXT PRIMARY KEY, ein TEXT, name TEXT, form_type TEXT,
  tax_period_end TEXT, amended INTEGER, grant_lines INTEGER,
  grants_paid_cents INTEGER, qualifies_as_funder INTEGER,
  source TEXT, source_batch TEXT, xml_sha256 TEXT);
CREATE TABLE IF NOT EXISTS grant_line (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  funder_ein TEXT, funder_name TEXT, recipient_name_raw TEXT,
  recipient_ein TEXT, recipient_city TEXT, recipient_state TEXT,
  amount_cents INTEGER, purpose_text TEXT, tax_period_end TEXT,
  filing_id TEXT, recipient_match_status TEXT, source TEXT, source_batch TEXT);
CREATE INDEX IF NOT EXISTS idx_grant_funder ON grant_line(funder_ein);
CREATE INDEX IF NOT EXISTS idx_grant_state ON grant_line(recipient_state);
"""

class Store:
    def __init__(self, path="grantledger.db"):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def upsert_filing(self, f):
        d = f.to_dict() if hasattr(f, "to_dict") else dict(f)
        self.db.execute(
            """INSERT OR REPLACE INTO filing VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (d["filing_id"], d["ein"], d["name"], d["form_type"],
             d.get("tax_period_end"), int(bool(d.get("amended"))),
             d.get("grant_lines", 0),
             d.get("grants_paid_cents", d.get("grants_paid_cents_lines", 0)),
             int(bool(d.get("qualifies_as_funder"))),
             d.get("source", "irs_990_xml"), d.get("source_batch"),
             d.get("xml_sha256")))

    def add_grants(self, grants):
        rows = []
        for g in grants:
            d = g.to_dict() if hasattr(g, "to_dict") else dict(g)
            rows.append((d["funder_ein"], d["funder_name"], d.get("recipient_name_raw"),
                         d.get("recipient_ein"), d.get("recipient_city"),
                         d.get("recipient_state"), d["amount_cents"],
                         d.get("purpose_text"), d.get("tax_period_end"),
                         d["filing_id"], d.get("recipient_match_status", "unmatched"),
                         d.get("source", "irs_990_xml"), d.get("source_batch")))
        self.db.executemany(
            "INSERT INTO grant_line (funder_ein,funder_name,recipient_name_raw,"
            "recipient_ein,recipient_city,recipient_state,amount_cents,purpose_text,"
            "tax_period_end,filing_id,recipient_match_status,source,source_batch) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)

    def load_sample_json(self, path):
        data = json.load(open(path, encoding="utf-8"))
        for f in data["filings"]:
            self.upsert_filing(f)
        self.add_grants(data["grants"])
        self.commit()
        return len(data["filings"]), len(data["grants"])

    def commit(self):
        self.db.commit()

    def stats(self):
        cur = self.db.execute(
            "SELECT (SELECT COUNT(*) FROM filing) filings,"
            " (SELECT COUNT(*) FROM filing WHERE qualifies_as_funder) funders,"
            " (SELECT COUNT(*) FROM grant_line) grants,"
            " (SELECT COALESCE(SUM(amount_cents),0) FROM grant_line) total_cents")
        return dict(cur.fetchone())
