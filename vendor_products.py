"""Cross-category supplier identities and evidence. No network, prices or eligibility."""
from hashlib import sha256
import json
import product_index
import vendor_lookup
import vendor_enrichment
import vendor_coverage
from pathlib import Path

DATA = Path(__file__).with_name("vendor_data")
DATE = "2026-12-20"
VERSION = DATE + ".1"
FILES = ("schema.sql", "identities.jsonl", "cell_review.jsonl", "product_evidence.jsonl")
DIGEST = "ae1931e4bc0c6e01b15183227c03918912a82a76825b3b7e0db583802f43eec8"
TYPES = {
    "cell_line": "Existing cell lines", "primary_cell": "Primary cells",
    "custom_cell_line": "Custom research cell lines", "derived_cell": "Differentiated cell models",
    "antibody": "Antibodies", "dna": "DNA", "rna": "RNA", "peptide": "Peptides",
    "enzyme": "Enzymes", "recombinant_protein": "Recombinant proteins",
    "assay_kit": "Assay kits", "consumable": "Lab consumables",
}


def _rows(data):
    return [json.loads(line) for line in data.splitlines()]


def install(db):
    """Atomic migration of the complete vendor dictionary. Leave source rows intact."""
    if db.in_transaction:
        raise ValueError("Install through a dedicated connection")
    files = [(DATA / name).read_bytes().replace(b"\r\n", b"\n") for name in FILES]
    if sha256(b"\0".join(files)).hexdigest() != DIGEST:
        raise ValueError("Unexpected product evidence checksum")
    schema, identities, reviews, evidence = files
    db.execute("PRAGMA foreign_keys=ON")
    with db:
        db.execute("BEGIN IMMEDIATE")
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE name='vendor_product_release'").fetchone()
        if not exists:
            # The fixed schema contains only simple CREATE statements.
            for statement in schema.decode().split(";"):
                if statement.strip():
                    db.execute(statement)
            db.execute("INSERT INTO vendor_product_release VALUES (?,?,?)", (VERSION, DATE, DIGEST))
            db.executemany("INSERT INTO product_type VALUES (?,?)", TYPES.items())
            db.executemany("INSERT INTO vendor_identity VALUES (?,?,?,?)", _rows(identities))
            db.executemany("INSERT INTO selectscience_cell_review VALUES (?,?,?,?)", _rows(reviews))
            db.executemany("INSERT INTO vendor_product_evidence VALUES (?,?,?,?,?,?)",
                           (row + [DATE] for row in _rows(evidence)))
        if [tuple(r) for r in db.execute("SELECT * FROM vendor_product_release")] != [(VERSION, DATE, DIGEST)]:
            raise ValueError("Incompatible vendor product release")
        upgraded = vendor_coverage.extend(db)
        indexed = product_index.install(db)
        profiled = vendor_lookup.install(db)
        enriched = vendor_enrichment.install(db)
        for table, rows in (("vendor_identity", identities), ("selectscience_cell_review", reviews),
                            ("vendor_product_evidence", evidence)):
            additions = {"vendor_identity": 29, "vendor_product_evidence": 856}.get(table, 0)
            if db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] != len(rows.splitlines()) + additions:
                raise ValueError("Incomplete " + table)
        if db.execute("""SELECT 1 FROM vendor_identity a
                      JOIN vendor_identity b ON b.member_id=a.vendor_id""").fetchone():
            raise ValueError("Canonical IDs must resolve in one step")
        category = {r[0] for r in db.execute("SELECT vendor_id FROM vd_ss_discovery WHERE cell_category")}
        reviewed = dict(db.execute("SELECT member_id,decision FROM selectscience_cell_review"))
        if category != set(reviewed) or db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Unreconciled vendor records")
        suppliers = {r[0] for r in db.execute("""SELECT member_id FROM vendor_member
                     JOIN cell_suppliers USING(vendor_id)""")}
        if any((v in suppliers) != (result == "include") for v, result in reviewed.items()):
            raise ValueError("Check cell evidence for " + str([v for v, result in reviewed.items()
                             if (v in suppliers) != (result == "include")]))
    return not exists or upgraded or indexed or profiled or enriched
