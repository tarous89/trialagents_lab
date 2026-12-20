"""Export a filterable directory with one row per canonical ID and no private credits."""
import argparse
from collections import defaultdict
from contextlib import closing
import csv
from pathlib import Path
import sqlite3

import product_index

CREDIT = "Cellosaurus release 57, SIB Swiss Institute of Bioinformatics, CC BY 4.0, normalized and grouped"


def _safe(value):
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def offerings(db, file):
    """One row per product association, with the most direct supporting source."""
    writer = csv.writer(file)
    writer.writerow(["Vendor", "Category", "Product", "Status", "Source URL", "Evidence type",
                     "Checked on", "Vendor ID", "Product ID", "Source count"])
    for row in db.execute("""WITH ranked AS (
        SELECT e.*,row_number() OVER (PARTITION BY e.vendor_id,e.product_id
        ORDER BY CASE basis WHEN 'published' THEN 1 WHEN 'directory' THEN 2
        WHEN 'indexed' THEN 3 ELSE 4 END, checked_on DESC, url, member_id) AS priority
        FROM product_evidence e)
        SELECT v.display_name,c.label,t.label,CASE p.listed WHEN 1 THEN 'Listed' ELSE 'Lead' END,
               e.url,e.basis,e.checked_on,p.vendor_id,p.product_id,p.sources
        FROM vendor_products p JOIN ranked e USING(vendor_id,product_id)
        JOIN vendors v USING(vendor_id) JOIN products t USING(product_id)
        JOIN product_categories c USING(category_id) WHERE e.priority=1
        ORDER BY p.listed DESC,lower(v.display_name),p.vendor_id,c.position,t.position"""):
        writer.writerow([_safe(row[0]), *row[1:]])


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
                     "Listed product names", "Product lead names",
                     "Listed categories without a listed product", "Other category leads",
                     *(item["product"] for item in menu), "SelectScience", "Scientist.com",
                     "Cellosaurus", "Antibody Registry", "Release", "Attribution"])
    for vendor, label, ss, sci, registry in db.execute("""SELECT vendor_id,display_name,
              in_selectscience,in_scientist,in_antibody_registry FROM vendors
              ORDER BY lower(display_name),vendor_id"""):
        flags = [products[vendor].get(item["product_id"], "") for item in menu]
        leads, broad = category[vendor]
        summaries = [" | ".join(item["product"] for item, flag in zip(menu, flags) if flag == status)
                     for status in ("Listed", "Lead")]
        writer.writerow([vendor, _safe(label), flags.count("Listed"), flags.count("Lead"), *summaries,
                         " | ".join(broad), " | ".join(leads), *flags,
                         *("Yes" if x else "" for x in (ss, sci, vendor in providers, registry)),
                         product_index.VERSION, CREDIT if vendor in providers else ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--offerings", action="store_true", help="Export one row per vendor-product pair")
    args = parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        with args.output.open("x", encoding="utf-8-sig", newline="") as file:
            (offerings if args.offerings else export)(db, file)
