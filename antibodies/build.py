"""Compile the v1 antibody templates to JSON or a template_version database."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

ROOT = Path(__file__).parent / "v1"


def load(name):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf-8"))


def definitions():
    manifest = load("templates")
    first = ("original_name", "identity_basis", "requested_rrid", "catalog_owner", "catalog_id",
             "lookup_status", "selection_required", "selected_reference", "rrid", "name", "registry_vendor",
             "registry_catalog", "variant_rule", "variant", "role", "target", "target_id",
             "reactivity", "recognized_species", "recognized_class", "recognized_detail",
             "applications", "validation", "validation_criteria", "host", "host_species",
             "clonality", "clone_id", "clone_id_priority", "conjugation", "conjugate",
             "conjugation_priority", "quantity", "unit", "pack_size", "pack_unit", "lot_rule",
             "lot_reference", "alternatives", "allowed_differences", "docs", "requirements",
             "region", "country", "postal_applicable", "postal_code", "city_region",
             "delivery_priority", "arrival_date", "reply_by")
    order = {k: i for i, k in enumerate(first)}
    for entry in manifest["templates"]:
        fields = [field for name in entry["blocks"] for field in load(name)]
        if len({f["key"] for f in fields}) != len(fields):
            raise ValueError(f"Duplicate key in {entry['template_id']}")
        fields.sort(key=lambda f: (f["stage"] == "preview", manifest["sections"].index(f["section"]),
                                   order.get(f["key"], len(first))))
        for field in fields:
            if "items_block" in field:
                field["fields"] = load(field.pop("items_block"))
        yield {**entry, "sections": manifest["sections"], "fields": fields}


def install(db):
    """Add missing definitions atomically, preserving other categories and pinned versions."""
    db.execute("SAVEPOINT install_antibody_templates")
    try:
        db.execute("""CREATE TABLE IF NOT EXISTS template_version (
            template_id TEXT NOT NULL, version INTEGER NOT NULL,
            category_id TEXT NOT NULL, template_name TEXT NOT NULL,
            definition TEXT NOT NULL CHECK(json_valid(definition)),
            PRIMARY KEY(template_id, version))""")
        for t in definitions():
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
        db.execute("ROLLBACK TO install_antibody_templates")
        raise
    finally:
        db.execute("RELEASE install_antibody_templates")


def build(target, export=None):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp) / "templates.sqlite"
        with closing(sqlite3.connect(staged)) as db:
            install(db)
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Database integrity check failed")
        target.hardlink_to(staged)
    if export:
        export = Path(export)
        export.mkdir(parents=True, exist_ok=True)
        for t in definitions():
            (export / (t["template_id"] + ".json")).write_text(
                json.dumps(t, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("target", type=Path)
    cli.add_argument("--export", type=Path, help="Directory for self-contained definitions")
    build(**vars(cli.parse_args()))
