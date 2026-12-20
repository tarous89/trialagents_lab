"""Install batch audit and sourced catalogue additions inside the product transaction."""
import json

DATE = "2026-12-20"


def snapshot(files):
    first, last, evidence = files
    data = json.loads(evidence)
    aliases = {old: new for old, new, *_ in data["aliases"]}
    outcomes = {}
    additions = []
    for member, product, basis, url, label in data["observations"]:
        if basis == "published" or member not in outcomes:
            outcomes[member] = "listed" if basis == "published" else "lead"
        additions.append((aliases.get(member, member), product, basis, url, label, DATE))
    rows = []
    for pos, line in enumerate((first + last).splitlines()):
        member, batch, priority, queries, urls = json.loads(line)
        if batch != pos // 150 + 1 or priority not in range(1, 6) or queries < 1 or urls < 0:
            raise ValueError("Invalid web screening record")
        rows.append((member, batch, priority, queries, urls, outcomes.get(member, "unknown")))
    cohort = {r[0] for r in rows}
    if len(rows) != 4581 or len(cohort) != 4581 or not (set(aliases) | set(outcomes)) <= cohort:
        raise ValueError("Unexpected web screening cohort")
    return rows, additions, sorted(map(tuple, data["aliases"]))


def install(db, files):
    rows, additions, aliases = snapshot(files)
    db.execute("""CREATE TABLE vendor_web_screen(
        member_id TEXT PRIMARY KEY REFERENCES discovery_pass2(member_id),
        batch INTEGER NOT NULL, priority INTEGER NOT NULL, queries INTEGER NOT NULL,
        result_urls INTEGER NOT NULL, outcome TEXT NOT NULL
        CHECK(outcome IN ('listed','lead','unknown'))) WITHOUT ROWID""")
    db.executemany("INSERT INTO vendor_web_screen VALUES (?,?,?,?,?,?)", rows)
    db.executemany("INSERT INTO vendor_identity VALUES (?,?,?,?)", aliases)
    for old, new, *_ in aliases:
        db.execute("UPDATE category_lead_evidence SET vendor_id=? WHERE vendor_id=?", (new, old))
    db.executemany("INSERT INTO catalogue_evidence VALUES (?,?,?,?,?,?)", additions)
    db.execute("""INSERT INTO vendor_products SELECT * FROM product_rollup WHERE true
        ON CONFLICT(vendor_id,product_id) DO UPDATE SET listed=excluded.listed,
        sources=excluded.sources""")


def validate(db, files):
    rows, additions, aliases = snapshot(files)
    if sorted(map(tuple, db.execute("SELECT * FROM vendor_web_screen"))) != sorted(rows):
        raise ValueError("Screening audit changed")
    if db.execute("""SELECT member_id FROM discovery_pass2
        WHERE outcome='unknown' AND searched_domain IS NULL
        EXCEPT SELECT member_id FROM vendor_web_screen LIMIT 1""").fetchone():
        raise ValueError("Unscreened directory record")
    for alias in aliases:
        if not db.execute("""SELECT 1 FROM vendor_identity WHERE member_id=?
            AND vendor_id=? AND reason=? AND url=?""", alias).fetchone():
            raise ValueError("Missing web identity mapping")
    return additions
