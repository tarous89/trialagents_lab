"""Compile the seven additional Lab categories into pinned quote forms."""
import argparse
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from antibodies import build as antibody

ROOT = Path(__file__).parent
CURRENT = 3
COUNTS = "pack item vial lane reaction test kit plate rack box pair".split()


def load(name, version=CURRENT):
    if version == 3:
        from quote_comment import load_block
        return load_block(load, name)
    if version != 2:
        raise ValueError("Unsupported product form version")
    if name in ("item", "request", "profile"):
        return antibody.load(name, 2)
    return json.loads((ROOT / "v2" / (name + ".json")).read_text(encoding="utf-8"))


def _configure(entry, fields, group):
    by_key = {f["key"]: f for f in fields}
    if len(by_key) != len(fields):
        raise ValueError(f"Duplicate field in {entry['template_id']}")
    by_key["category"]["choices"] = [entry["product_id"]]
    if "format_label" in entry:
        label = entry["format_label"]
        by_key["format"].update(label=label, placeholder=label,
                                question=f"Which {label.lower()} do you need?")
    service = entry["group"] == "service"
    units = group["units"]
    by_key["unit"]["choices"] = units if service else [*units, "pack"]
    by_key["quantity"]["integer_if"]["in"] = [u for u in by_key["unit"]["choices"] if u in COUNTS]
    if service:
        fields[:] = [f for f in fields if f["key"] not in
                     ("pack_size", "pack_unit", "alternatives", "requirements")]
        by_key["quantity"]["rule"] = by_key["quantity"]["ai_instruction"] = (
            "Copy a stated number of items for indicative pricing. Otherwise omit.")
        by_key["unit"]["rule"] = by_key["unit"]["ai_instruction"] = "Use item for an explicit item count."
    else:
        by_key["pack_unit"]["choices"] = units
        by_key["pack_size"]["integer_if"]["in"] = [u for u in units if u in COUNTS]
        by_key["pack_size"]["visible_if"]["in"] = [
            u for u in by_key["unit"]["choices"] if u in ("pack", "box", "rack")]
        by_key["pack_size"]["paired_with"] = "pack_unit"
        by_key["pack_unit"].update(required="Optional", paired_with="pack_size",
                                   visible_if=by_key["pack_size"]["visible_if"])
        del by_key["pack_unit"]["required_if"]
        rule = "Use a stated unit supported by this product. Keep pack count and contents separate."
        by_key["unit"].update(rule=rule, ai_instruction=rule)
        by_key["requirements"]["suggestions"] = ["Same lot", "Certificate of analysis", "Safety data sheet"]

    def check(rule):
        if "all" in rule or "any" in rule:
            for part in rule.get("all", rule.get("any")):
                check(part)
            return
        parent = by_key[rule["field"]]
        if "in" in rule and not set(rule["in"]).issubset(parent["choices"]):
            raise ValueError(f"Invalid condition on {parent['key']}")

    for field in fields:
        for predicate in ("visible_if", "required_if", "require_when", "integer_if"):
            if predicate in field:
                check(field[predicate])
        if field.get("paired_with") and field["paired_with"] not in by_key:
            raise ValueError(f"Missing dependency for {field['key']}")


def definitions(version=CURRENT):
    if version == 3:
        from quote_comment import extend
        for pinned in definitions(2):
            yield extend(pinned)
        return
    manifest = load("templates", version)
    groups = load("groups", version)
    blocks = {}
    seen = set()
    for entry in manifest["templates"]:
        pid = entry["product_id"]
        if (pid in seen or entry["version"] != version or entry["subtype"] != pid
                or entry["template_id"] != entry["category_id"] + "." + pid):
            raise ValueError(f"Invalid template for {pid}")
        seen.add(pid)
        fields = []
        for name in entry["blocks"]:
            if name not in blocks:
                blocks[name] = load(name, version)
            fields.extend(deepcopy(blocks[name]))
        _configure(entry, fields, groups[entry["group"]])
        sections = manifest["sections"]
        fields.sort(key=lambda f: (f["stage"] == "preview", sections.index(f["section"])))
        yield {**entry, "fields": fields, "sections": sections}


def install(db, version=CURRENT):
    """Add the whole set or none of it. Never overwrite an existing revision."""
    db.execute("SAVEPOINT install_product_forms")
    try:
        db.execute("""CREATE TABLE IF NOT EXISTS template_version (
            template_id TEXT NOT NULL, version INTEGER NOT NULL,
            category_id TEXT NOT NULL, template_name TEXT NOT NULL,
            definition TEXT NOT NULL CHECK(json_valid(definition)),
            PRIMARY KEY(template_id, version))""")
        for t in definitions(version):
            key = t["template_id"], t["version"]
            row = db.execute("""SELECT category_id, template_name, definition FROM template_version
                                WHERE template_id=? AND version=?""", key).fetchone()
            expected = (t["category_id"], t["template_name"], t)
            if row is None:
                db.execute("""INSERT INTO template_version
                    (template_id,version,category_id,template_name,definition) VALUES (?,?,?,?,?)""",
                           (*key, *expected[:2], json.dumps(t, ensure_ascii=False)))
            elif (row[0], row[1], json.loads(row[2])) != expected:
                raise ValueError(f"Conflicting pinned template {key}")
    except Exception:
        db.execute("ROLLBACK TO install_product_forms")
        raise
    finally:
        db.execute("RELEASE install_product_forms")


def build(target, export=None, version=CURRENT):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp) / "templates.sqlite"
        with closing(sqlite3.connect(staged)) as db:
            install(db, version)
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Template database failed integrity check")
        target.hardlink_to(staged)
    if export:
        export = Path(export)
        export.mkdir(parents=True, exist_ok=True)
        for t in definitions(version):
            with (export / (t["template_id"] + ".json")).open("x", encoding="utf-8") as file:
                file.write(json.dumps(t, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("target", type=Path)
    cli.add_argument("--export", type=Path)
    cli.add_argument("--version", type=int, choices=(2, 3), default=CURRENT)
    build(**vars(cli.parse_args()))
