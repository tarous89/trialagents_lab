"""Recheck decisions in the private, manually reviewed pilot CSV without network access."""
import csv
from pathlib import Path
import sqlite3
import sys

from vendor_lookup import lookup


def replay(db, rows):
    counts = [0, 0, 0, 0]
    for row in rows:
        def reviewed_page(pattern):
            if pattern != row["search_pattern"].format(query=row["query"]):
                raise ValueError("Search profile changed")
            return dict(state=row["page_review"], variant_checked=row["page_review"] == "live",
                        url=row["source"], title=row["observed_title"], sku=row["observed_sku"],
                        pack=row["pack"], offer=dict(title=row["observed_title"],
                        sku=row["observed_sku"], pack=row["pack"], display=row["display"]))

        result = lookup(db, row["vendor_id"], row["product_id"], row["query"], reviewed_page)
        price = result.get("price") or {}
        if (result["status"] != row["replay"] or price.get("amount", "") != row["amount"]
                or (price.get("currency") or ("ambiguous $" if price else "")) != row["currency"]):
            raise ValueError("Decision changed for " + row["vendor_id"])
        counts[0] += 1
        counts[1] += result["status"] == "matched"
        counts[2] += bool(price)
        counts[3] += bool(price.get("currency"))
    return counts


if __name__ == "__main__":
    conn = sqlite3.connect(Path(sys.argv[1]).resolve().as_uri() + "?mode=ro", uri=True)
    with open(sys.argv[2], encoding="utf-8-sig", newline="") as source:
        print("Requests, matches, prices, known currencies", replay(conn, csv.DictReader(source)))
    conn.close()
