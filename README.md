# GrantLedger

A conservative, searchable grants and funders dataset built from open government sources, starting with IRS Form 990.

GrantLedger pulls data from multiple open sources, cleans and unifies it into one dataset, and makes it easy to search in a UI. Conservative means a record is in only when a source proves it: EIN is the join key, provenance rides on every row, and an organization counts as a funder only when an authoritative filing shows grants paid above zero.

## First source: IRS Form 990
- Form 990 series e-file XML (990, 990-EZ, 990-PF, 990-T), updated monthly: grants paid, revenue, expenses, assets, mission statements.
- Exempt Organizations Business Master File, keyed by EIN.
- Publication 78 eligibility data.
- Automatic revocation list.
- Form 990-N e-Postcard filings.

## Status
Prototype, 2026-12-27: 12 real Form 990-PF filings parsed into the gold schema, 125 grant lines, $1,031,080 in filed grants, 9 of 12 qualified as funders under the conservative rule. See `docs/prototype-findings.md` and `data/prototype-output.json`.

## Docs
- `docs/schema-and-conservative-rules.md`: layers, core tables, conservative rules, validation gates, search UI contract.
- `docs/prototype-findings.md`: what the first real slice taught us.

## Pipeline
- `pipeline/prototype.py`: streams the IRS TEOS index, range-extracts individual 990-PF XML returns from batch zips, parses grant lines into the gold schema. Note: some IRS batch zips use Deflate64 compression; the prototype handles it with `inflate64`.

## License
Code: MIT (to be confirmed). Source data: IRS public disclosure data.
