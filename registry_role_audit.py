"""Reproduce the aggregate antibody role leads from a private, matching Registry file."""
import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

from product_index import DATA
from vendor_coverage import check_labels

ROLE = re.compile(r"\b(primary|secondary) antibod(?:y|ies)\b", re.I)
EXCLUDE = re.compile(
    r"\b(kits?|controls?|negative|pre[- ]?adsorption|diluent|reagents?|cocktail|conjugation|buffer|"
    r"blocking|detection system|enhancer|set|mix|panel|pairs?|standard|isotype|only)\b|"
    r"\bfor (?:the |use with )?(?:primary|secondary) antibod", re.I)


def signals(names, mapped):
    counts = Counter()
    for label, name in names:
        if label not in mapped or EXCLUDE.search(name):
            continue
        roles = set(ROLE.findall(name.lower()))
        if len(roles) == 1:
            counts[label, roles.pop() + "_antibody"] += 1
    return [[label, role, n] for (label, role), n in sorted(counts.items())]


def audit(db, refs):
    check_labels(refs.execute("SELECT vendor,count(*) FROM ab_reference GROUP BY vendor"))
    mapped = {r[0] for r in db.execute("SELECT label FROM registry_label WHERE member_id IS NOT NULL")}
    names = refs.execute("""SELECT vendor,ab_name FROM ab_reference
        WHERE ab_name LIKE '%primary antibod%' OR ab_name LIKE '%secondary antibod%'""")
    rows = signals(names, mapped)
    pinned = (DATA / "registry_roles.jsonl").read_text(encoding="utf-8").splitlines()
    if rows != list(map(json.loads, pinned)):
        raise ValueError("Registry roles differ from the pinned release")
    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("registry", type=Path)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True)) as db, \
         closing(sqlite3.connect(args.registry.resolve().as_uri() + "?mode=ro", uri=True)) as refs:
        print("Verified role signals", audit(db, refs))
