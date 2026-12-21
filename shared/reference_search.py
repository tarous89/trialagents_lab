"""Read-only public references. Search results do not imply stock or verified identity."""
from pathlib import Path
import gzip
import hashlib
import io
import json
import lzma
import re
import sqlite3
import sys
import time

DIGEST = '9a75139d6847d434965b1d48384819490503ccd78c41d266826f3baf7d17892d'


def build(src, runtime):
    # Directory URLs are leads only. Classify links by published product aliases,
    # never as a confirmed item or a verified match for a seller.
    with gzip.open(src/'shared/catalogue.json.gz') as stream:
        products = json.load(stream)
    aliases = {}
    for product in products:
        for term in product['aliases']:
            aliases.setdefault(term,set()).add(product['product_id'])
    for term,pid in [('gloves','lab_glove'),('elisa','elisa_kit'),('microplates','microplate'),
                     ('vials','sample_vial'),('centrifuge tube','lab_tube'),('flasks','lab_flask')]:
        aliases.setdefault(term,set()).add(pid)
    pages = {p['product_id']:[] for p in products}
    for path in (src/'cell_lines/selectscience_v1').glob('items-*.jsonl.xz'):
        with lzma.open(path,'rt') as stream:
            for line in stream:
                kind,slug,*_ = json.loads(line)
                words = slug.replace('-', ' ').split()
                ids = set()
                if kind=='antibody':
                    ids.update(['primary_antibody','secondary_antibody'])
                elif kind=='product':
                    for i in range(len(words)):
                        for width in range(1,min(6,len(words)-i)+1):
                            ids.update(aliases.get(' '.join(words[i:i+width]),()))
                for pid in ids:
                    pages[pid].append([kind,slug])
    (runtime/'catalogue-pages.json').write_text(json.dumps(pages))
    cells = (src/'shared/references/cell.00').read_bytes()
    if hashlib.sha256(cells).hexdigest() != '04e0098aca2e09801d9709f6096be431cd0235de281bb55be3122ce813702733':
        raise ValueError('Cellosaurus index is incomplete')
    dest = runtime/'cell-references.sqlite'
    dest.unlink(missing_ok=True)
    conn = sqlite3.connect(dest)
    conn.execute('CREATE VIRTUAL TABLE refs USING fts5(name,brand,code,rrid,detail=none,columnsize=0)')
    with lzma.open(io.BytesIO(cells),'rt',encoding='utf8') as stream:
        count = conn.executemany('INSERT INTO refs VALUES(?,?,?,?)',
            (line.rstrip('\n').split('\t') for line in stream)).rowcount
    if count != 105701:
        raise ValueError('Incomplete provider references')
    conn.commit()
    conn.close()
    chunks = sorted((src/'shared/references').glob('ref.*'))
    packed = b''.join(p.read_bytes() for p in chunks)
    if hashlib.sha256(packed).hexdigest() != DIGEST:
        raise ValueError('Antibody reference index is incomplete')
    path = runtime/'references.sqlite'
    if path.exists() and (runtime/'references.version').exists() and (runtime/'references.version').read_text() == DIGEST:
        return
    path.unlink(missing_ok=True)
    (runtime/'references.version').unlink(missing_ok=True)
    db = sqlite3.connect(path)
    db.executescript("""
      PRAGMA journal_mode=OFF;
      PRAGMA synchronous=OFF;
      PRAGMA cache_size=-16384;
      CREATE VIRTUAL TABLE refs USING fts5(name,brand,code,rrid,detail=none,columnsize=0);
    """)
    with lzma.open(io.BytesIO(packed),'rt',encoding='utf8') as stream:
        count = db.executemany('INSERT INTO refs VALUES(?,?,?,?)',
            (line.rstrip('\n').split('\t') for line in stream)).rowcount
    if count != 2924896:
        raise ValueError('Incomplete antibody catalogue')
    db.commit()
    db.close()
    (runtime/'references.version').write_text(DIGEST)


def search(query, pid):
    tokens = re.findall(r'[^\W_]+', query.casefold())[:8]
    if not tokens or len(''.join(tokens)) < 2:
        return []
    if pid not in ('primary_antibody','secondary_antibody','cell_line'):
        return []
    filename = 'cell-references.sqlite' if pid=='cell_line' else 'references.sqlite'
    db = sqlite3.connect('file:'+filename+'?mode=ro&immutable=1',uri=True)
    start = time.monotonic()
    db.set_progress_handler(lambda: time.monotonic()-start > 1, 2000)
    try:
        if tokens[0]=='rrid':
            tokens=tokens[1:]
        if not tokens:
            return []
        expr = ' AND '.join('"'+t+'"' for t in tokens)
        sql = 'SELECT name,brand,code,rrid FROM refs WHERE refs MATCH ? LIMIT 48'
        rows = list(db.execute(sql, (expr,)))
        if not rows and len(tokens[-1]) >= 3:
            rows = list(db.execute(sql, (expr+'*',)))
        key = query.strip().casefold().removeprefix('rrid:').strip()
        rows = sorted(set(rows),key=lambda r:(key not in (r[2].casefold(),r[3].casefold()),len(r[0]),r))
        return rows[:12]
    finally:
        db.close()


if __name__ == '__main__':
    pid, query = json.load(sys.stdin)
    terms = re.findall(r'[^\W_]+',query.casefold())[:8]
    pages = json.loads(Path('catalogue-pages.json').read_text()).get(pid,[])
    matches = [p for p in pages if terms and all(t in p[1] for t in terms)][:12]
    print(json.dumps(dict(rows=search(query,pid),pages=matches)))
