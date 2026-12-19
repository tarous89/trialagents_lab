"""Build a fresh SQLite reference database and six self-contained JSON documents."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import tempfile

from . import registry

ROOT = Path(__file__).parent / "v1"


def load(name):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf-8"))


def definitions():
    manifest = load("templates")
    for entry in manifest["templates"]:
        fields = [f for block in entry["blocks"] for f in load(block)]
        first = ["original_name", "identity_basis", "selected_accession", "cellosaurus_id",
                 "name", "confirmed_label", "species", "confirmed_species", "source_rule",
                 "bank", "catalog_owner", "catalog_id", "quantity", "unit", "pack_rule",
                 "units_per_pack", "docs", "requirements", "region", "country", "postal_applicable",
                 "postal_code", "city_region", "delivery_priority", "arrival_date"]
        order = {k: i for i, k in enumerate(first)}
        fields.sort(key=lambda f: (f["stage"] == "preview", manifest["sections"].index(f["section"]),
                                   order.get(f["key"], len(first))))
        for field in fields:
            if "items_block" in field:
                field["fields"] = load(field.pop("items_block"))
        yield {**entry, "sections": manifest["sections"], "fields": fields}


def build(target, release=None, export=None):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    templates = list(definitions())
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        path = Path(temp) / "new.sqlite"
        db = sqlite3.connect(path)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                db.execute("""CREATE TABLE template_version (
                    template_id TEXT NOT NULL, version INTEGER NOT NULL,
                    category_id TEXT NOT NULL, template_name TEXT NOT NULL,
                    definition TEXT NOT NULL CHECK(json_valid(definition)),
                    PRIMARY KEY(template_id, version))""")
                for t in templates:
                    db.execute("INSERT INTO template_version VALUES(?,?,?,?,?)",
                               (t["template_id"], t["version"], t["category_id"],
                                t["template_name"], json.dumps(t, ensure_ascii=False)))
                if release:
                    registry.import_release(db, release)
            if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise ValueError("Database integrity check failed")
        finally:
            db.close()
        if target.exists():
            raise FileExistsError(f"Choose an unused output path: {target}")
        os.link(path, target)
    if export:
        export.mkdir(parents=True, exist_ok=True)
        for t in templates:
            (export / (t["template_id"] + ".json")).write_text(
                json.dumps(t, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("target", type=Path)
    cli.add_argument("--release", type=Path, help="Local cellosaurus.txt (version 57.0)")
    cli.add_argument("--export", type=Path, help="Directory for expanded JSON definitions")
    args = cli.parse_args()
    build(args.target, args.release, args.export)
