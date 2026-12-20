CREATE TABLE product_index_release(version TEXT PRIMARY KEY, digest TEXT NOT NULL);
CREATE VIEW vendors AS SELECT * FROM vendor_directory;
CREATE TABLE product_categories(
    category_id TEXT PRIMARY KEY NOT NULL, label TEXT UNIQUE NOT NULL, position INTEGER NOT NULL UNIQUE
);
CREATE TABLE products(
    product_id TEXT PRIMARY KEY NOT NULL, label TEXT NOT NULL UNIQUE,
    category_id TEXT NOT NULL REFERENCES product_categories, position INTEGER NOT NULL,
    UNIQUE(category_id,position)
);
CREATE TABLE product_assignments(
    member_id TEXT NOT NULL REFERENCES vd_vendor, product_code TEXT NOT NULL REFERENCES product_type,
    basis TEXT NOT NULL, url TEXT NOT NULL, product_id TEXT NOT NULL REFERENCES products,
    PRIMARY KEY(member_id,product_code,basis,url,product_id)
) WITHOUT ROWID;
CREATE TABLE registry_role_signal(
    label TEXT NOT NULL REFERENCES registry_label, product_id TEXT NOT NULL REFERENCES products,
    observations INTEGER NOT NULL CHECK(observations>0),
    PRIMARY KEY(label,product_id)
) WITHOUT ROWID;
CREATE VIEW product_evidence AS
    SELECT m.vendor_id,e.member_id,a.product_id,e.basis,e.url,e.detail,e.checked_on
    FROM product_assignments a JOIN vendor_product_evidence e USING(member_id,product_code,basis,url)
    JOIN vendor_member m USING(member_id)
    UNION ALL
    SELECT m.vendor_id,r.member_id,r.product_id,'registry',r.url,
           r.label||' / explicit role in '||r.observations||' Registry names',r.checked_on
    FROM (SELECT l.member_id,s.product_id,l.label,s.observations,e.url,e.checked_on
          FROM registry_role_signal s JOIN registry_label l USING(label)
          JOIN vendor_product_evidence e ON e.member_id=l.member_id AND e.product_code='antibody'
          AND e.basis='registry' AND e.detail=l.label||' / '||l.reference_count||' references') r
    JOIN vendor_member m USING(member_id);
CREATE TABLE vendor_products(
    vendor_id TEXT NOT NULL REFERENCES vd_vendor, product_id TEXT NOT NULL REFERENCES products,
    listed INTEGER NOT NULL CHECK(listed IN (0,1)), sources INTEGER NOT NULL CHECK(sources>0),
    PRIMARY KEY(vendor_id,product_id)
) WITHOUT ROWID;
CREATE INDEX by_product_status ON vendor_products(product_id,listed,vendor_id);
CREATE VIEW product_rollup AS
    SELECT vendor_id,product_id,max(basis IN ('published','directory')) listed,count(*) sources
    FROM product_evidence GROUP BY vendor_id,product_id;
CREATE TABLE category_lead_evidence(
    vendor_id TEXT NOT NULL REFERENCES vd_vendor, category_id TEXT NOT NULL REFERENCES product_categories,
    member_id TEXT NOT NULL REFERENCES vd_vendor, basis TEXT NOT NULL, url TEXT NOT NULL,
    detail TEXT NOT NULL, checked_on TEXT NOT NULL,
    PRIMARY KEY(vendor_id,category_id,member_id,basis,url,detail)
) WITHOUT ROWID;
CREATE INDEX leads_by_category ON category_lead_evidence(category_id,vendor_id);
CREATE VIEW category_leads AS
    SELECT e.vendor_id,e.category_id,max(e.basis IN ('published','directory')) category_listed,
           count(*) sources,coalesce(p.has_listing,0) has_listed_product,
           p.vendor_id IS NULL AS category_only
    FROM category_lead_evidence e LEFT JOIN (
        SELECT v.vendor_id,t.category_id,max(v.listed) has_listing
        FROM vendor_products v JOIN products t USING(product_id) GROUP BY v.vendor_id,t.category_id
    ) p USING(vendor_id,category_id)
    GROUP BY e.vendor_id,e.category_id;
CREATE VIEW product_counts AS
    SELECT p.category_id,p.product_id,p.label,
        count(v.vendor_id) AS identified,coalesce(sum(v.listed),0) AS listed,
        count(v.vendor_id)-coalesce(sum(v.listed),0) AS lead_only
    FROM products p LEFT JOIN vendor_products v USING(product_id)
    JOIN product_categories t USING(category_id)
    GROUP BY p.product_id ORDER BY t.position,p.position;
CREATE VIEW category_counts AS
    WITH pairs AS (
        SELECT v.vendor_id,p.category_id,v.listed,1 AS specific
        FROM vendor_products v JOIN products p USING(product_id)
        UNION ALL SELECT vendor_id,category_id,category_listed,0 FROM category_leads
    ), merged AS (
        SELECT vendor_id,category_id,max(listed) documented,max(specific) specific,
               max(listed AND specific) exact_listing
        FROM pairs GROUP BY vendor_id,category_id
    )
    SELECT t.category_id,t.label,count(m.vendor_id) AS identified,coalesce(sum(m.documented),0) AS listed,
           coalesce(sum(m.exact_listing),0) AS product_listed,
           coalesce(sum(NOT m.specific),0) AS category_only,
           coalesce(sum(m.documented AND NOT m.exact_listing),0) AS listed_without_product
    FROM product_categories t LEFT JOIN merged m USING(category_id)
    GROUP BY t.category_id ORDER BY t.position;
