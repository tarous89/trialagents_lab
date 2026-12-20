"""Build a separate SQLite snapshot from a local four-field CC0 CSV."""
import argparse
from contextlib import closing, contextmanager
import csv
from datetime import date
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
import zipfile


COLUMNS = {
    "rrid": {"rrid", "antibodyrrid", "antibodyid", "abid"},
    "vendor": {"vendor", "vendorname"},
    "catalog": {"catalog", "catalogno", "catalognumber", "catnum", "catno", "catalognum"},
    "citation": {"propercitation", "citation", "rridcitation"},
}
SCHEMA = """
CREATE TABLE ab_reference(
    rrid TEXT NOT NULL, vendor TEXT NOT NULL, catalog TEXT NOT NULL, citation TEXT NOT NULL,
    PRIMARY KEY(rrid, vendor, catalog, citation)
) WITHOUT ROWID;
CREATE TABLE ab_release(
    origin TEXT NOT NULL, retrieved TEXT NOT NULL, sha256 TEXT PRIMARY KEY, header TEXT NOT NULL,
    source_rows INTEGER NOT NULL, unique_rows INTEGER NOT NULL, distinct_rrids INTEGER NOT NULL,
    incomplete_rows INTEGER NOT NULL
);
"""


@contextmanager
def _stream(path):
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            members = [m for m in archive.infolist() if m.filename.lower().endswith(".csv")
                       and not m.filename.startswith("__MACOSX/")]
            if len(members) != 1:
                raise ValueError("Expected one CSV in the archive")
            with archive.open(members[0]) as raw:
                yield raw
    else:
        opener = gzip.open if path.suffix.lower() == ".gz" else open
        with opener(path, "rb") as raw:
            yield raw


def _identifier(value):
    match = re.fullmatch(r"(?:RRID:\s*)?(AB_[0-9]+)", value.strip(), re.I)
    if not match:
        raise ValueError("Expected AB_<digits> or RRID:AB_<digits>")
    return match[1].upper()


def _positions(header):
    keys = [re.sub("[^a-z0-9]", "", col.lower()) for col in header]
    order = [i for aliases in COLUMNS.values() for i, key in enumerate(keys) if key in aliases]
    if len(keys) != 4 or len(set(order)) != 4 or any(
            sum(k in aliases for k in keys) != 1 for aliases in COLUMNS.values()):
        raise ValueError(f"Unrecognized CC0 header. Review the export before import: {header!r}")
    return order


def build(source, destination, *, origin, retrieved):
    source, destination = Path(source), Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    if origin not in ("registry-export", "resolver-sample", "test"):
        raise ValueError("Unknown origin")
    date.fromisoformat(retrieved)
    with source.open("rb") as data:
        digest = hashlib.file_digest(data, "sha256").hexdigest()
    destination.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        staged = Path(tmp) / "index.sqlite"
        with closing(sqlite3.connect(staged)) as db:
            db.executescript(SCHEMA)
            with _stream(source) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as stream:
                reader = csv.reader(stream, strict=True)
                header = next(reader, [])
                order = _positions(header)
                count = 0

                def records():
                    nonlocal count
                    for row in reader:
                        if not row:
                            continue
                        if len(row) != 4 or any("\0" in val for val in row):
                            raise ValueError(f"Malformed row at line {reader.line_num}")
                        identifier, vendor, catalog, citation = (row[i].strip() for i in order)
                        try:
                            rrid = _identifier(identifier)
                        except ValueError as exc:
                            raise ValueError(f"Invalid RRID at line {reader.line_num}") from exc
                        count += 1
                        yield rrid, vendor, catalog, citation

                db.executemany("INSERT INTO ab_reference VALUES (?,?,?,?) ON CONFLICT DO NOTHING", records())
            if not count:
                raise ValueError("No reference rows")
            db.execute("CREATE INDEX ab_by_vendor ON ab_reference(vendor COLLATE NOCASE, catalog)")
            unique, incomplete = db.execute(
                "SELECT count(*),sum(vendor='' OR catalog='' OR citation='') FROM ab_reference"
            ).fetchone()
            ids = db.execute("SELECT count(*) FROM (SELECT DISTINCT rrid FROM ab_reference)").fetchone()[0]
            stats = dict(origin=origin, retrieved=retrieved, sha256=digest, header=header,
                         source_rows=count, unique_rows=unique, distinct_rrids=ids, incomplete_rows=incomplete)
            db.execute("INSERT INTO ab_release VALUES (?,?,?,?,?,?,?,?)",
                       (origin, retrieved, digest, json.dumps(header), count, unique, ids, incomplete))
            db.commit()
            if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise ValueError("SQLite integrity check failed")
        # Hard link within the same filesystem. Never overwrite an existing snapshot.
        destination.hardlink_to(staged)
    return stats


def references(db, *, rrid=None, vendor=None, catalog=None):
    """Return all evidence for one key. No seller selection or availability claims."""
    if rrid is not None and vendor is None and catalog is None:
        where, values = "rrid=?", (_identifier(rrid),)
    elif rrid is None and vendor and catalog and vendor.strip() and catalog.strip():
        where, values = "vendor=? COLLATE NOCASE AND catalog=?", (vendor.strip(), catalog.strip())
    else:
        raise ValueError("Supply an RRID or both vendor and catalog number")
    query = "SELECT rrid,vendor,catalog,citation FROM ab_reference WHERE " + where
    return [dict(zip(COLUMNS, row), verified=False) for row in db.execute(query, values)]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("destination", type=Path)
    cli.add_argument("--origin", required=True, choices=["registry-export", "resolver-sample"])
    cli.add_argument("--retrieved", required=True, help="Export retrieval date YYYY-MM-DD")
    print(json.dumps(build(**vars(cli.parse_args())), indent=2))
