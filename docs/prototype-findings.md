# GrantLedger prototype run (2026-12-27)

Real IRS data, no mocks. Streamed the IRS TEOS 2025 index, took the first 12 Form 990-PF filings, range-extracted only those XML returns from their batch zips (no full zip downloads), parsed grant lines into the gold schema.

## Results
- 12 filings parsed, 125 grant lines, $1,031,080 in filed grants.
- 9 of 12 qualified as funders under the conservative rule (authoritative filing shows grants paid above zero).
- 3 did not qualify: filings with zero grant lines. They stay in the dataset as organizations, not funders. The rule bites exactly as designed.
- 0 quarantined in this slice.
- Largest: BIC Educational Foundation, 14 grants, $642,511 (tax period ending 2025-06-30).
- Most grants: Amin & Rubina Chikhalia Foundation, 66 grant lines, $87,677.

## Findings that change the design
1. Recipient EIN is almost never on the 990-PF grant line. Recipients arrive as name + city + state + purpose + amount. So recipient resolution is a name-matching problem from day one, and the conservative default (unmatched, excluded from recipient totals) will be the common case, not the edge case. The Business Master File join by normalized name + state is the first resolver to build, with a suggestion queue.
2. Some IRS batch zips use Deflate64 compression (method 9), which Python's zipfile cannot read. The pipeline needs an inflate64 step or a different extractor. Found by hitting it, not by reading docs.
3. Purpose text is free-form and terse ("CONTRIBUTION", "OPERATIONAL EXPENSES", "BELL TOWER RENOVATION"). A light keyword tag layer is realistic; a clean taxonomy mapping is not, at least not conservatively.
4. Range extraction works: individual returns can be pulled from batch zips without downloading hundreds of MB, which makes incremental monthly updates cheap.

## Files
- prototype-output.json: filings, grants, quarantine in the gold schema, with provenance (source batch, filing id, XML hash).
- Pipeline code lives in the project workspace (prototype.py).
