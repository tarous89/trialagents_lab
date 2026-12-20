"""One row per canonical organization. Export public evidence and review gaps only."""
import argparse
from collections import defaultdict
from contextlib import closing
import csv
from pathlib import Path
import sqlite3

import vendor_coverage

CREDIT = "Cellosaurus release 57, SIB Swiss Institute of Bioinformatics, CC BY 4.0, normalized and grouped"


def export(db, file):
    vendor_coverage.validate(db)
    sources = defaultdict(set)
    evidence = defaultdict(set)
    labels = defaultdict(set)
    outcomes = defaultdict(set)
    for i, url in db.execute("""SELECT m.vendor_id,e.url FROM vd_profile p JOIN vd_evidence e
                ON e.id=p.evidence_id JOIN vendor_member m ON m.member_id=p.vendor_id
                WHERE e.source IN ('SelectScience','Scientist.com')"""):
        sources[i].add(url)
    for i, code, basis, url in db.execute("""SELECT m.vendor_id,e.product_code,e.basis,e.url
                FROM vendor_product_evidence e JOIN vendor_member m USING(member_id)
                WHERE product_code IN ('cell_line','primary_cell','custom_cell_line')"""):
        evidence[i].add(f"{code} ({basis}) {url}")
    for i, name in db.execute("""SELECT m.vendor_id,c.label FROM cellosaurus_coverage c
                JOIN vd_provider p USING(provider_id) JOIN vendor_member m ON m.member_id=p.vendor_id"""):
        labels[i].add(name)
    for i, outcome in db.execute("SELECT vendor_id,outcome FROM restored_provider_review"):
        outcomes[i].add(outcome)

    def join(items):
        return " | ".join(sorted(items))

    def safe(value):
        return "'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")) else value

    writer = csv.writer(file)
    writer.writerow(["Vendor","Vendor ID","Evidence status","Listed cell offer","Existing lines",
                     "Primary cells","Custom lines","Cellosaurus","SelectScience","Scientist.com",
                     "Antibody Registry","Restored candidate outcome","Structured references",
                     "Web references","Provider labels","Cell evidence","Directory profiles",
                     "Snapshot","Attribution"])
    for row in db.execute("""SELECT display_name,vendor_id,status,listed,cell_line,primary_cell,
           custom_cell_line,provider_labels>0,in_selectscience,in_scientist,in_antibody_registry,
           structured_refs,web_refs FROM cell_catalogue ORDER BY listed DESC,status,lower(display_name),vendor_id"""):
        i = row[1]
        values = [*row[:3], *("Yes" if x else "" for x in row[3:11]), join(outcomes[i]),
                  *row[11:], join(labels[i]), join(evidence[i]), join(sources[i]),
                  vendor_coverage.DATE, CREDIT if labels[i] else ""]
        writer.writerow(map(safe, values))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        with args.output.open("x", encoding="utf-8-sig", newline="") as out:
            export(conn, out)
