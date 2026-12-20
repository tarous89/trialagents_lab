CREATE TABLE vendor_product_release (
    version TEXT PRIMARY KEY, checked_on TEXT NOT NULL, digest TEXT NOT NULL
);
CREATE TABLE product_type (
    code TEXT PRIMARY KEY, label TEXT UNIQUE NOT NULL
);
-- Source IDs remain the keys for all catalogue, territory and delivery records.
CREATE TABLE vendor_identity (
    member_id TEXT PRIMARY KEY REFERENCES vd_vendor(id),
    vendor_id TEXT NOT NULL REFERENCES vd_vendor(id),
    reason TEXT NOT NULL, url TEXT NOT NULL,
    CHECK(member_id <> vendor_id)
);
CREATE INDEX identity_by_supplier ON vendor_identity(vendor_id);
CREATE VIEW vendor_member AS
    SELECT v.id AS member_id, coalesce(i.vendor_id,v.id) AS vendor_id, v.display_name
    FROM vd_vendor v LEFT JOIN vendor_identity i ON v.id=i.member_id;
CREATE VIEW vendor_directory AS
    SELECT m.vendor_id,
        CASE m.vendor_id WHEN 'lead-018' THEN 'Rose BioSolutions'
          WHEN 'ss-charles-river' THEN 'Charles River Laboratories'
          WHEN 'ss-raybiotech-inc' THEN 'RayBiotech'
          WHEN 'cs-kerafast' THEN 'Kerafast'
          WHEN 'cs-kyinno' THEN 'KYinno'
          WHEN 'cs-kcl' THEN 'King’s College London'
          WHEN 'cs-jax' THEN 'The Jackson Laboratory'
          WHEN 'cs-nci-pdmr' THEN 'NCI Patient-Derived Models Repository'
          WHEN 'cs-sigma-aldrich' THEN 'Merck Life Science / Sigma-Aldrich'
          ELSE v.display_name END AS display_name,
        max(m.member_id NOT LIKE 'ss-%') AS in_original_500,
        max(d.vendor_id IS NOT NULL) AS in_selectscience,
        max(coalesce(d.cell_category,0)) AS in_cell_category,
        count(*) AS source_ids
    FROM vendor_member m JOIN vd_vendor v ON v.id=m.vendor_id
    LEFT JOIN vd_ss_discovery d ON d.vendor_id=m.member_id GROUP BY m.vendor_id;
CREATE TABLE selectscience_cell_review (
    member_id TEXT PRIMARY KEY REFERENCES vd_vendor(id),
    decision TEXT NOT NULL CHECK(decision IN ('include','hold')),
    reason TEXT NOT NULL, url TEXT NOT NULL
);
CREATE TABLE vendor_product_evidence (
    member_id TEXT NOT NULL REFERENCES vd_vendor(id),
    product_code TEXT NOT NULL REFERENCES product_type(code),
    basis TEXT NOT NULL CHECK(basis IN ('published','directory','indexed','registry')),
    url TEXT NOT NULL CHECK(url LIKE 'https://%' OR url LIKE 'http://%'),
    detail TEXT NOT NULL,
    checked_on TEXT NOT NULL,
    PRIMARY KEY (member_id,product_code,basis,url,detail)
) WITHOUT ROWID;
CREATE INDEX evidence_by_type ON vendor_product_evidence(product_code,member_id);
CREATE VIEW vendor_product AS
    SELECT m.vendor_id,e.product_code,
           max(e.basis IN ('published','directory')) AS listed,
           max(e.basis='published') AS public_page,
           max(e.basis='directory') AS directory_listing,
           max(e.basis='indexed') AS indexed,
           max(e.basis='registry') AS registry_match, count(*) AS sources
    FROM vendor_product_evidence e JOIN vendor_member m USING(member_id)
    GROUP BY m.vendor_id,e.product_code;
CREATE VIEW cell_suppliers AS
    SELECT d.*, products.cell_line, products.primary_cell, products.custom_cell_line,
           products.other_types
    FROM vendor_directory d JOIN (
        SELECT vendor_id, max(product_code='cell_line') AS cell_line,
               max(product_code='primary_cell') AS primary_cell,
               max(product_code='custom_cell_line') AS custom_cell_line,
               sum(product_code NOT IN ('cell_line','primary_cell','custom_cell_line','derived_cell')) AS other_types
        FROM vendor_product WHERE listed GROUP BY vendor_id
    ) products USING(vendor_id)
    WHERE products.cell_line OR products.primary_cell OR products.custom_cell_line;
