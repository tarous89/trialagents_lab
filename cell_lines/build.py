"""Build a fresh SQLite reference database and six self-contained JSON documents."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import tempfile

from . import registry

ROOT = Path(__file__).parent
CURRENT = 3


def load(name, version=CURRENT):
    if version == 3:
        from quote_comment import load_block
        return load_block(load, name)
    if version not in (1, 2):
        raise ValueError("Unsupported cell template version")
    return json.loads((ROOT / f"v{version}" / (name + ".json")).read_text(encoding="utf-8"))


def definitions(version=CURRENT):
    if version == 3:
        from quote_comment import extend
        for pinned in definitions(2):
            yield extend(pinned)
        return
    manifest = load("templates", version)
    for entry in manifest["templates"]:
        fields = [f for block in entry["blocks"] for f in load(block, version)]
        if len({f["key"] for f in fields}) != len(fields):
            raise ValueError(f"Duplicate key in {entry['template_id']}")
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
                field["fields"] = load(field.pop("items_block"), version)
        yield {**entry, "sections": manifest["sections"], "fields": fields}


def install(db, version=CURRENT):
    """Add missing definitions atomically, preserving other categories and pinned versions."""
    db.execute("SAVEPOINT install_cell_templates")
    try:
        db.execute("""CREATE TABLE IF NOT EXISTS template_version (
            template_id TEXT NOT NULL, version INTEGER NOT NULL,
            category_id TEXT NOT NULL, template_name TEXT NOT NULL,
            definition TEXT NOT NULL CHECK(json_valid(definition)),
            PRIMARY KEY(template_id, version))""")
        for t in definitions(version):
            key = t["template_id"], t["version"]
            existing = db.execute("""SELECT category_id, template_name, definition
                FROM template_version WHERE template_id=? AND version=?""", key).fetchone()
            if existing is None:
                db.execute("""INSERT INTO template_version
                    (template_id,version,category_id,template_name,definition) VALUES (?,?,?,?,?)""",
                           (*key, t["category_id"], t["template_name"], json.dumps(t, ensure_ascii=False)))
            elif (existing[0] != t["category_id"] or existing[1] != t["template_name"]
                  or json.loads(existing[2]) != t):
                raise ValueError(f"Conflicting pinned template {key}")
    except Exception:
        db.execute("ROLLBACK TO install_cell_templates")
        raise
    finally:
        db.execute("RELEASE install_cell_templates")


def build(target, release=None, export=None, version=CURRENT):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    templates = list(definitions(version))
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        path = Path(temp) / "new.sqlite"
        db = sqlite3.connect(path)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                install(db, version)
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
    cli.add_argument("--version", type=int, choices=(1, 2, 3), default=CURRENT)
    args = cli.parse_args()
    build(args.target, args.release, args.export, args.version)
