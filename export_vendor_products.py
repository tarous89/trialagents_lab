"""Export a filterable directory with one row per canonical ID and no private credits."""
import argparse
from collections import defaultdict
from contextlib import closing
import csv
from pathlib import Path
import sqlite3

import product_index

CREDIT = "Cellosaurus release 57, SIB Swiss Institute of Bioinformatics, CC BY 4.0, normalized and grouped"


def export(db, file):
    menu = product_index.menu(db)
    products = defaultdict(dict)
    category = defaultdict(lambda: ([], []))
    for vendor, product, listed in db.execute("SELECT vendor_id,product_id,listed FROM vendor_products"):
        products[vendor][product] = "Listed" if listed else "Lead"
    for vendor, label, listed in db.execute("""SELECT vendor_id,t.label,category_listed
            FROM category_leads JOIN product_categories t USING(category_id)
            WHERE NOT has_listed_product ORDER BY t.position"""):
        category[vendor][int(listed)].append(label)
    providers = {row[0] for row in db.execute("""SELECT DISTINCT vendor_id
                 FROM category_lead_evidence WHERE basis='provider'""")}
    writer = csv.writer(file)
    writer.writerow(["Vendor ID", "Vendor", "Listed products", "Product leads",
                     "Listed categories without a listed product", "Other category leads",
                     *(item["product"] for item in menu), "SelectScience", "Scientist.com",
                     "Cellosaurus", "Antibody Registry", "Release", "Attribution"])
    for vendor, label, ss, sci, registry in db.execute("""SELECT vendor_id,display_name,
              in_selectscience,in_scientist,in_antibody_registry FROM vendors
              ORDER BY lower(display_name),vendor_id"""):
        flags = [products[vendor].get(item["product_id"], "") for item in menu]
        leads, broad = category[vendor]
        if label.lstrip().startswith(("=", "+", "-", "@")):
            label = "'" + label
        writer.writerow([vendor, label, flags.count("Listed"), flags.count("Lead"),
                         " | ".join(broad), " | ".join(leads), *flags,
                         *("Yes" if x else "" for x in (ss, sci, vendor in providers, registry)),
                         product_index.VERSION, CREDIT if vendor in providers else ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        with args.output.open("x", encoding="utf-8-sig", newline="") as file:
            export(db, file)
