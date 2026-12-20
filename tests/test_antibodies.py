from contextlib import closing
import gzip
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
import zipfile

from antibodies.registry import build, references


class TestAntibodies(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.out = self.root / "example.sqlite"
        self.header = "Vendor,Cat Num,RRID,Proper Citation\n"
        self.row = 'Example,001-A,AB_1,"Example, RRID:AB_1"\n'

    def load(self, source, origin="test"):
        return build(source, self.out, origin=origin, retrieved="2026-12-20")

    def read(self):
        return closing(sqlite3.connect(self.out.as_uri() + "?mode=ro", uri=True))

    def test_resolver_sample(self):
        sample = Path(__file__).resolve().parents[1] / "antibodies" / "resolver_sample.csv"
        stats = self.load(sample, "resolver-sample")
        self.assertEqual((stats["distinct_rrids"], stats["unique_rows"]), (1, 2))
        with self.read() as db:
            rows = references(db, rrid="RRID:AB_90755")
            self.assertEqual({row["vendor"] for row in rows}, {"Millipore", "Sigma-Aldrich"})
            self.assertTrue(all(not row["verified"] for row in rows))
            self.assertEqual(db.execute("SELECT origin FROM ab_release").fetchone()[0], "resolver-sample")

    def test_multiple_ids_and_duplicates(self):
        source = self.root / "test.csv.gz"
        with gzip.open(source, "wt", encoding="utf-8-sig") as file:
            file.write(self.header + self.row * 2 + self.row.replace("AB_1", "AB_2") + ",,AB_3,\n")
        stats = self.load(source)
        self.assertEqual((stats["source_rows"], stats["unique_rows"], stats["incomplete_rows"]), (4, 3, 1))
        with self.read() as db:
            self.assertEqual(len(references(db, vendor="example", catalog="001-A")), 2)
            self.assertEqual(references(db, vendor="Example", catalog="1-A"), [])
            self.assertEqual(references(db, vendor="Example", catalog="001-a"), [])
            self.assertEqual(references(db, rrid="AB_9"), [])
            with self.assertRaises(ValueError):
                references(db, catalog="001-A")
        with self.assertRaises(FileExistsError):
            self.load(source)

    def test_weekly_export(self):
        source = self.root / "weekly.csv"
        header = "rrid,ab_name,catalog_num,cat_alt,vendor_name,proper_citation\n"
        row = 'AB_42,Example,0001,"002, 003",Vendor,Citation\n'
        source.write_text(header + row * 2 + row.replace("Example", ""), encoding="utf-8")
        stats = self.load(source, "registry-export")
        self.assertEqual((stats["source_rows"], stats["unique_rows"], stats["distinct_rrids"]), (3, 2, 1))
        with self.read() as db:
            rows = references(db, rrid="AB_42")
            self.assertEqual({r["ab_name"] for r in rows}, {"Example", ""})
            self.assertEqual({r["cat_alt"] for r in rows}, {"002, 003"})
            self.assertFalse(references(db, vendor="Vendor", catalog="002"))

    def test_sample_cannot_be_mistaken_for_bulk(self):
        source = self.root / "partial.csv"
        source.write_text(self.header + self.row, encoding="utf-8")
        with self.assertRaises(ValueError):
            self.load(source, "registry-export")
        self.assertFalse(self.out.exists())

    def test_zip(self):
        source = self.root / "test.zip"
        with zipfile.ZipFile(source, "w") as archive:
            archive.writestr("data.csv", self.header + self.row)
        self.assertEqual(self.load(source)["unique_rows"], 1)

    def test_reject_ambiguous_zip(self):
        source = self.root / "test.zip"
        with zipfile.ZipFile(source, "w") as archive:
            for name in ("one.csv", "two.csv"):
                archive.writestr(name, self.header + self.row)
        with self.assertRaises(ValueError):
            self.load(source)
        self.assertFalse(self.out.exists())

    def test_bad_input_never_publishes(self):
        source = self.root / "test.csv"
        for data in ("", self.header, self.header + self.row + "short,row\n",
                     self.header + self.row + "v,c,OTHER_1,x\n",
                     self.header.replace("Vendor", "Name") + self.row,
                     self.header.replace("Vendor", "Vendor,Target") + self.row,
                     self.header.replace("Vendor", "RRID") + self.row):
            with self.subTest(data=data):
                source.write_text(data, encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.load(source)
                self.assertFalse(self.out.exists())
