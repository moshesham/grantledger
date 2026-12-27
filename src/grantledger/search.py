"""Search over the gold store: funders with their grant lines."""
def search(store, q="", funders_only=True, state=None, min_amount_cents=None,
           sort="grants_paid", limit=50):
    like = f"%{q.lower()}%"
    sql = """SELECT f.* FROM filing f WHERE 1=1"""
    args = []
    if funders_only:
        sql += " AND f.qualifies_as_funder = 1"
    if q:
        sql += """ AND (lower(f.name) LIKE ? OR f.ein LIKE ? OR EXISTS (
          SELECT 1 FROM grant_line g WHERE g.filing_id = f.filing_id AND (
            lower(coalesce(g.recipient_name_raw,'')) LIKE ? OR
            lower(coalesce(g.recipient_city,'')) LIKE ? OR
            lower(coalesce(g.recipient_state,'')) LIKE ? OR
            lower(coalesce(g.purpose_text,'')) LIKE ?)))"""
        args += [like, like, like, like, like, like]
    order = "f.grants_paid_cents DESC" if sort == "grants_paid" else "f.grant_lines DESC"
    sql += f" ORDER BY {order} LIMIT ?"
    args.append(limit)
    results = []
    for row in store.db.execute(sql, args):
        f = dict(row)
        gsql = "SELECT * FROM grant_line WHERE filing_id = ?"
        gargs = [f["filing_id"]]
        if state:
            gsql += " AND recipient_state = ?"; gargs.append(state.upper())
        if min_amount_cents is not None:
            gsql += " AND amount_cents >= ?"; gargs.append(min_amount_cents)
        if q:
            gsql += """ AND (lower(coalesce(recipient_name_raw,'')) LIKE ? OR
              lower(coalesce(recipient_city,'')) LIKE ? OR
              lower(coalesce(recipient_state,'')) LIKE ? OR
              lower(coalesce(purpose_text,'')) LIKE ? OR
              lower(funder_name) LIKE ? OR funder_ein LIKE ?)"""
            gargs += [like] * 6
        gsql += " ORDER BY amount_cents DESC"
        f["grants"] = [dict(g) for g in store.db.execute(gsql, gargs)]
        if state or min_amount_cents is not None:
            if not f["grants"]:
                continue
        results.append(f)
    return results
