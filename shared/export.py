"""Run from repo root with LAB_VENDOR_DB pointing at the audited offline build."""
import gzip
import json
from pathlib import Path
import lab_mcp

# The runtime applies commercial_form during the build. Keep the existing
# form definitions unchanged when refreshing only the vendor directory.
archive = Path("shared/catalogue.json.gz")
forms = {p["product_id"]: p["form"] for p in json.loads(gzip.decompress(archive.read_bytes()))} if archive.exists() else {}
with lab_mcp.database() as db:
    products = []
    for row in db.execute("SELECT product_id, label, category_id FROM products ORDER BY category_id,position"):
        p = dict(row)
        pid = p["product_id"]
        p["form"] = forms.get(pid) or lab_mcp.form(pid)
        p["aliases"] = [r[0] for r in db.execute("SELECT lookup_key FROM product_alias WHERE product_id=? ORDER BY lookup_key",(pid,))]
        sellers = []
        offset = 0
        while offset is not None:
            page = lab_mcp.shortlist(pid, offset, 100)
            sellers.extend(page["candidates"])
            offset = page["next_offset"]
        for v in sellers:
            match = db.execute("SELECT url FROM catalogue_evidence WHERE product_id=? AND vendor_id=? ORDER BY url LIMIT 1",(pid,v["vendor_id"])).fetchone()
            if match:
                v["catalogue_url"] = match[0]
        products.append(dict(p, vendors=sellers))
    assert len(products) == 46 and sum(len(p["vendors"]) for p in products) == 2506
    assert len({v["vendor_id"] for p in products for v in p["vendors"]}) == 1021
    data = json.dumps(products, ensure_ascii=False, separators=(",",":")).encode()
    Path("shared/catalogue.json.gz").write_bytes(gzip.compress(data, mtime=0))
