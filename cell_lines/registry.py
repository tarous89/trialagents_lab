"""Local identity lookup only. No vendor data or fulfillment decisions."""
import hashlib
import json
import re
import unicodedata
from collections import defaultdict

URL = "https://ftp.expasy.org/databases/cellosaurus/cellosaurus.txt"
VERSION = "57.0"
DIGEST = "3b5a9fc56b49854230ae90fb7cee57a3bf9f961df98be215a634203526f476ef"
COUNT = 169026
CREDIT = ("Cellosaurus, SIB Swiss Institute of Bioinformatics, release " + VERSION
          + ". Selected identity fields and normalized aliases. CC BY 4.0 "
          + "https://creativecommons.org/licenses/by/4.0/")


def normalize(text):
    # Preserve punctuation and clone suffixes. Avoid lossy fuzzy matching.
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def records(stream):
    row = defaultdict(list)
    for line in stream:
        if line.startswith("ID   "):
            if row:
                raise ValueError("Missing record terminator")
        elif not row:
            continue
        if line.strip() == "//":
            yield row
            row = defaultdict(list)
        elif line[:2] in {"ID", "AC", "AS", "SY", "OX", "CA", "HI"}:
            row[line[:2]].append(line[5:].strip())
        elif line.startswith(("CC   Problematic cell line:", "CC   Caution:")):
            row["review"].append(True)
    if row:
        raise ValueError("Truncated release")


def create_index(db, stream):
    db.execute("CREATE TABLE cell_identity (accession TEXT PRIMARY KEY, facts TEXT NOT NULL)")
    db.execute("""CREATE TABLE cell_alias (
        alias TEXT, accession TEXT REFERENCES cell_identity,
        PRIMARY KEY(alias, accession)) WITHOUT ROWID""")
    count = 0
    for row in records(stream):
        ac, = row["AC"]
        name, = row["ID"]
        category, = row["CA"]
        if not re.fullmatch("CVCL_[A-Z0-9]{4}", ac):
            raise ValueError(ac)
        species = [s.split(" ! ", 1)[1] for s in row["OX"]]
        facts = dict(name=name, cellosaurus_id=ac, registry_category=category,
                     species=species, parent_reference=[h.split()[0] for h in row["HI"]],
                     needs_review=bool(row["review"]))
        db.execute("INSERT INTO cell_identity VALUES (?,?)", (ac, json.dumps(facts, ensure_ascii=False)))
        aliases = {normalize(name), normalize(ac)}
        for text in row["SY"] + row["AS"]:
            aliases.update(normalize(v) for v in text.split(";") if v.strip())
        db.executemany("INSERT INTO cell_alias VALUES (?,?)", ((a, ac) for a in sorted(aliases)))
        count += 1
    return count


def import_release(db, path):
    with open(path, "rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != DIGEST:
            raise ValueError("Unexpected Cellosaurus file. Check release and SHA-256.")
        source.seek(0)
        count = create_index(db, (line.decode("utf-8") for line in source))
    if count != COUNT:
        raise ValueError(f"Expected {COUNT} records, got {count}")
    db.execute("CREATE TABLE registry_release (version TEXT PRIMARY KEY, sha256 TEXT, url TEXT, attribution TEXT)")
    db.execute("INSERT INTO registry_release VALUES (?,?,?,?)", (VERSION, DIGEST, URL, CREDIT))


def resolve(db, query):
    key = re.sub(r"^rrid:\s*(?=cvcl_)", "", normalize(query))
    matches = [json.loads(r[0]) for r in db.execute(
        """SELECT facts FROM cell_alias JOIN cell_identity USING(accession)
           WHERE alias = ? ORDER BY accession""", (key,))]
    if len(matches) != 1:
        return {"status": "ambiguous" if matches else "unresolved", "candidates": matches}
    record = matches[0]
    if record["needs_review"]:
        return {"status": "review", "candidates": matches}
    return {"status": "resolved", "record": record}


def identify(db, query, selected_accession=None):
    """A user selection must actually be among the candidates for the name."""
    result = resolve(db, query)
    if not selected_accession:
        return result
    choice = resolve(db, selected_accession)
    if choice["status"] != "resolved":
        return choice
    if not re.fullmatch(r"(?:rrid:\s*)?cvcl_[a-z0-9]{4}", normalize(selected_accession)):
        return {"status": "conflict"}
    candidates = result.get("candidates", [result.get("record")])
    if choice["record"] not in candidates:
        return {"status": "conflict"}
    return choice
