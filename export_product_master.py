"""Export one row per product, including entries without vendor evidence."""
import argparse
from contextlib import closing
import csv
from pathlib import Path
import sqlite3


def export(db, file):
    rows = db.execute("""SELECT category,category_id,label,product_id,definition,
                        aliases,listed,lead_only,identified FROM product_master""")
    writer = csv.writer(file)
    writer.writerow(["Category", "Category ID", "Product", "Product ID", "Scope",
                     "Aliases", "Listed vendors", "Additional leads", "Identified vendors"])
    writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        with args.output.open("x", encoding="utf-8-sig", newline="") as file:
            export(db, file)
