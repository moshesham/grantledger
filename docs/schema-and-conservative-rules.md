# GrantLedger: schema and conservative rules (v0.1, 2026-12-27)

Aim: pull grants and funders data from multiple open sources, clean and unify it into one conservative dataset that is easier to search in a UI. First source: IRS Form 990.

## Design principles
1. Conservative means: a record is in only when a source proves it. Absence of evidence is stored as unknown, never as zero or false.
2. Provenance on every row: source, source record id, retrieved at, source vintage.
3. Raw is immutable. Cleaning creates new layers; it never overwrites raw.
4. EIN is the organization join key. Name matching is a suggestion queue, never a silent merge.
5. Amended filings supersede, never delete. History stays queryable.
6. Money is integer cents plus currency. Dates are dates. Unknown stays null.

## Layers
- bronze: raw files as downloaded (IRS XML zips, BMF, Pub 78, revocation, 990-N), with file hash and download timestamp.
- silver: parsed, typed, one row per source record (filing, grant line, organization snapshot).
- gold: unified entities the UI searches (organization, funder profile, grant, filing summary).
- quarantine: records that failed validation, with the rule that rejected them. Quarantine is a feature, not a trash can: counts are published.

## Core tables (gold)
### organization
- ein (PK, 9 digits, validated), legal_name, dba_names[], org_type (501c3, 501c4, foundation, other), ntee_code, address (city, state, zip, country), website, ruling_year, pub78_eligible (bool/null), revoked_at (date/null), status (active, revoked, unknown), first_seen_at, last_seen_at, provenance

### filing
- filing_id (PK, IRS object id), ein (FK), form_type (990, 990EZ, 990PF, 990T, 990N), tax_period_begin, tax_period_end, filed_at, amended (bool), supersedes_filing_id (FK/null), is_authoritative (bool), total_revenue_cents, total_expenses_cents, total_assets_cents, grants_paid_cents, mission_text, source_url, provenance

### grant
- grant_id (PK, hash of filing_id + line identity), funder_ein (FK), recipient_name_raw, recipient_ein (FK/null), recipient_city, recipient_state, amount_cents, purpose_text, tax_period_end, filing_id (FK), recipient_match_status (ein_exact, name_suggested, unmatched), provenance

### funder_profile (derived, one row per organization that qualifies)
- ein (PK/FK), qualifies_as_funder (bool), qualification_basis (990PF grants paid / 990 Schedule I / other), latest_tax_period, grants_paid_latest_cents, grant_count_latest, median_grant_cents, top_recipient_states[], top_purposes[], years_of_grant_history, data_freshness (fresh, stale, unknown)

### source_record (provenance spine)
- source (irs_990_xml, irs_bmf, irs_pub78, irs_revocation, irs_990n, future sources), source_record_id, retrieved_at, source_vintage, file_hash, row_hash

## Conservative rules
1. Funder rule: an organization is a funder only if an authoritative filing shows grants paid greater than zero. Self-description never qualifies.
2. Authoritative filing rule: for one EIN and tax period, the latest amended filing wins; earlier versions stay stored with is_authoritative = false.
3. EIN rule: grants join to recipients by EIN only. Name-only recipient matches are stored as suggestions with match_status, excluded from totals until confirmed.
4. Revocation rule: organizations on the revocation list stay in the dataset with status = revoked and are excluded from default search, never deleted.
5. Pub 78 rule: eligibility is tri-state (eligible, not listed, unknown). Not listed is not the same as ineligible.
6. Small-org rule: 990-N filers appear as organizations with filing presence only; no financials are inferred for them.
7. Amount rule: grant amounts come only from filed lines. Totals are sums of filed lines, labeled as filed totals; if lines and reported total disagree, both are kept and the gap is flagged.
8. Freshness rule: every profile shows its latest tax period. Stale (no filing in 3+ years) is labeled stale, not removed.
9. Dedup rule: identical grant lines within one filing are kept once with a duplicate_count; across filings they are separate grants.
10. No-inference rule: no imputed revenue, no guessed EINs, no merged organizations without an EIN or a human-confirmed match.

## Validation gates (silver to gold)
- EIN format and checksum-style sanity; invalid EIN goes to quarantine.
- Tax period end after begin; filed_at not in the future beyond source vintage.
- Amounts non-negative; negative grant lines quarantined for review.
- Filing must reference a known or newly created organization row.
- Row counts and grant sums reconciled per filing against reported totals; mismatches flagged, not forced.

## Search UI contract
- Search by name, EIN, city/state, NTEE, purpose keywords.
- Filters: funder only, state, grant size band, latest tax period, status (active default), pub78 eligible.
- Every result shows: latest tax period, grants paid (filed), source badges, freshness label.
- Every number clicks through to the filing it came from.

## Open decisions
- Grant purpose taxonomy: keep raw text plus a light keyword tag set, or map to NTEE-style categories?
- Recipient name matching: manual review queue from day one, or EIN-only in v1?
- Refresh cadence: monthly to match IRS postings.
- Next sources after IRS: Grants.gov, USAspending, state charity registries.
