CREATE TABLE catalogue_evidence (
    vendor_id TEXT NOT NULL REFERENCES vd_vendor(id),
    product_id TEXT NOT NULL REFERENCES products,
    basis TEXT NOT NULL CHECK(basis IN ('published','indexed')),
    url TEXT NOT NULL CHECK(url LIKE 'https://%' OR url LIKE 'http://%'),
    detail TEXT NOT NULL, checked_on TEXT NOT NULL,
    PRIMARY KEY(vendor_id,product_id)
) WITHOUT ROWID;
DROP VIEW vendor_directory;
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
          WHEN 'lead-004' THEN 'Discovery Life Sciences / AllCells'
          WHEN 'lead-009' THEN 'AnaBios / Cell Systems'
          WHEN 'cs-discoverx' THEN 'Eurofins Discovery / DiscoverX'
          ELSE v.display_name END AS display_name,
        max(m.member_id NOT LIKE 'ss-%' AND m.member_id NOT LIKE 'sci-%'
            AND m.member_id NOT LIKE 'aborg-%' AND m.member_id NOT LIKE 'web-%') AS in_original_500,
        max(d0.vendor_id IS NOT NULL) AS in_selectscience,
        max(d.slug IS NOT NULL) AS in_cell_category,
        count(*) AS source_ids,
        max(s.member_id IS NOT NULL) AS in_scientist,
        max(a.member_id IS NOT NULL) AS in_antibody_registry
    FROM vendor_member m JOIN vd_vendor v ON v.id=m.vendor_id
    LEFT JOIN vd_ss_company d0 ON d0.vendor_id=m.member_id
    LEFT JOIN (SELECT DISTINCT slug FROM vd_ss_cell_page) d ON d.slug=d0.slug
    LEFT JOIN (SELECT DISTINCT member_id FROM scientist_profile) s USING(member_id)
    LEFT JOIN (SELECT DISTINCT member_id FROM registry_label WHERE member_id IS NOT NULL) a USING(member_id)
    GROUP BY m.vendor_id;
DROP VIEW product_evidence;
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
    JOIN vendor_member m USING(member_id)
    UNION ALL
    SELECT vendor_id,vendor_id,product_id,basis,url,detail,checked_on
    FROM catalogue_evidence;
