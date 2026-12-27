"""grantledger CLI: ingest, search, serve."""
import argparse
import json
import sys
from .store import Store
from .search import search

def main(argv=None):
    p = argparse.ArgumentParser(prog="grantledger")
    p.add_argument("--db", default="grantledger.db")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("ingest-sample", help="load the bundled real IRS sample JSON")
    s.add_argument("path", nargs="?", default="data/prototype-output.json")

    s = sub.add_parser("ingest-irs", help="pull live IRS 990-PF filings")
    s.add_argument("--year", type=int, default=2025)
    s.add_argument("--limit", type=int, default=100)
    s.add_argument("--return-type", default="990PF")

    s = sub.add_parser("search", help="search funders and grants")
    s.add_argument("query", nargs="?", default="")
    s.add_argument("--all", action="store_true", help="include non-funders")
    s.add_argument("--state")
    s.add_argument("--sort", default="grants_paid",
                   choices=["grants_paid", "grant_count"])

    sub.add_parser("stats", help="dataset counts")
    s = sub.add_parser("serve", help="run the search UI + API")
    s.add_argument("--port", type=int, default=8000)

    args = p.parse_args(argv)
    store = Store(args.db)

    if args.cmd == "ingest-sample":
        n_f, n_g = store.load_sample_json(args.path)
        print(f"loaded {n_f} filings, {n_g} grants -> {args.db}")
    elif args.cmd == "ingest-irs":
        from .irs import stream_index, fetch_returns
        from .parse import parse_990pf
        rows = list(stream_index(args.year, args.return_type, args.limit))
        n_f = n_g = n_q = 0
        for row, raw in fetch_returns(rows, args.year):
            filing, grants, quarantine = parse_990pf(
                raw, row["OBJECT_ID"], row["XML_BATCH_ID"],
                fallback_ein=row["EIN"], fallback_name=row["TAXPAYER_NAME"])
            store.upsert_filing(filing)
            store.add_grants(grants)
            n_f += 1; n_g += len(grants); n_q += len(quarantine)
            print(filing.name, filing.ein, filing.grant_lines,
                  f"${filing.grants_paid_cents/100:,.0f}",
                  "funder" if filing.qualifies_as_funder else "not a funder")
        store.commit()
        print(f"ingested {n_f} filings, {n_g} grants, {n_q} quarantined")
    elif args.cmd == "search":
        for f in search(store, args.query, funders_only=not args.all,
                        state=args.state, sort=args.sort):
            print(f"{f['name']}  EIN {f['ein']}  period {f['tax_period_end']}  "
                  f"{f['grant_lines']} grants  ${f['grants_paid_cents']/100:,.0f}"
                  f"{'' if f['qualifies_as_funder'] else '  [not a funder]'}")
            for g in f["grants"][:5]:
                print(f"    ${g['amount_cents']/100:,.0f}  {g['recipient_name_raw']}"
                      f"  {g['recipient_city']}, {g['recipient_state']}"
                      f"  {g['purpose_text']}")
    elif args.cmd == "stats":
        print(json.dumps(store.stats(), indent=2))
    elif args.cmd == "serve":
        from .api import serve
        serve(args.db, args.port)
    return 0

if __name__ == "__main__":
    sys.exit(main())
