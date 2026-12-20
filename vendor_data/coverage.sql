CREATE TABLE coverage_release(version TEXT PRIMARY KEY, digest TEXT NOT NULL);
CREATE TABLE cellosaurus_coverage(
    provider_id TEXT PRIMARY KEY REFERENCES vd_provider, label TEXT NOT NULL,
    structured_refs INTEGER NOT NULL, web_refs INTEGER NOT NULL,
    previous_id TEXT NOT NULL REFERENCES vd_vendor, previously_listed INTEGER NOT NULL,
    CHECK(structured_refs>=0 AND web_refs>=0 AND structured_refs+web_refs>0)
) WITHOUT ROWID;
CREATE TABLE cellosaurus_archive(label TEXT PRIMARY KEY, archived_pages INTEGER NOT NULL);
CREATE TABLE scientist_profile(
    slug TEXT PRIMARY KEY, member_id TEXT NOT NULL REFERENCES vd_vendor,
    match_basis TEXT NOT NULL, match_url TEXT NOT NULL
) WITHOUT ROWID;
CREATE TABLE registry_label(
    label TEXT PRIMARY KEY, reference_count INTEGER NOT NULL CHECK(reference_count>0),
    member_id TEXT REFERENCES vd_vendor, match_basis TEXT NOT NULL,
    CHECK((member_id IS NULL)=(match_basis IN ('citation','unresolved')))
) WITHOUT ROWID;
CREATE INDEX registry_by_member ON registry_label(member_id);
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
            AND m.member_id NOT LIKE 'aborg-%') AS in_original_500,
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
CREATE VIEW cell_catalogue AS
    WITH providers AS (
      SELECT m.vendor_id,sum(c.structured_refs) structured_refs,sum(c.web_refs) web_refs,
             count(*) provider_labels, max(NOT previously_listed) restored
      FROM cellosaurus_coverage c JOIN vd_provider p USING(provider_id)
      JOIN vendor_member m ON p.vendor_id=m.member_id GROUP BY m.vendor_id
    ), hints AS (
      SELECT vendor_id FROM vendor_product WHERE indexed AND
      product_code IN ('cell_line','primary_cell','custom_cell_line') GROUP BY vendor_id
    )
    SELECT d.*,coalesce(p.structured_refs,0) structured_refs,coalesce(p.web_refs,0) web_refs,
           coalesce(p.provider_labels,0) provider_labels,coalesce(p.restored,0) restored,
           coalesce(s.cell_line,0) cell_line,coalesce(s.primary_cell,0) primary_cell,
           coalesce(s.custom_cell_line,0) custom_cell_line,
           s.vendor_id IS NOT NULL AS listed,
           CASE WHEN s.cell_line OR s.primary_cell THEN 'existing_or_primary'
                WHEN s.custom_cell_line THEN 'custom_only'
                WHEN p.structured_refs>0 THEN 'structured_reference'
                WHEN p.web_refs>0 THEN 'web_reference'
                ELSE 'indexed_only' END AS status
    FROM vendor_directory d LEFT JOIN providers p USING(vendor_id)
    LEFT JOIN cell_suppliers s USING(vendor_id) LEFT JOIN hints h USING(vendor_id)
    WHERE p.vendor_id IS NOT NULL OR s.vendor_id IS NOT NULL OR h.vendor_id IS NOT NULL;
CREATE VIEW directory_profile AS
    SELECT 'Scientist.com' AS source,slug,member_id FROM scientist_profile
    UNION ALL SELECT 'SelectScience',slug,vendor_id FROM vd_ss_company;
CREATE VIEW profile_classification AS
    SELECT f.source,f.slug,f.member_id,m.vendor_id,t.code AS product_code,
      CASE WHEN p.listed THEN 'listed'
           WHEN p.registry_match THEN 'registry'
           WHEN c.provider_id IS NOT NULL THEN 'provider_reference'
           WHEN p.indexed THEN 'indexed'
           ELSE 'unknown' END AS status
    FROM directory_profile f JOIN vendor_member m USING(member_id)
    CROSS JOIN product_type t
    LEFT JOIN vendor_product p ON p.vendor_id=m.vendor_id AND p.product_code=t.code
    LEFT JOIN (SELECT mm.vendor_id,min(cc.provider_id) provider_id
       FROM cellosaurus_coverage cc JOIN vd_provider vp USING(provider_id)
       JOIN vendor_member mm ON mm.member_id=vp.vendor_id GROUP BY mm.vendor_id
    ) c ON c.vendor_id=m.vendor_id AND t.code='cell_line';
CREATE VIEW profile_screen AS
    SELECT p.source,p.slug,p.member_id,p.vendor_id,
           CASE WHEN max(p.status='listed') THEN 'listed'
                WHEN max(p.status!='unknown') THEN 'lead'
                ELSE 'unknown' END AS assessment,
           group_concat(CASE WHEN p.status='listed' THEN p.product_code END) AS listed_categories,
           group_concat(CASE WHEN p.status NOT IN ('listed','unknown') THEN p.product_code END) AS lead_categories,
           r.decision AS cell_review,r.reason AS cell_review_reason
    FROM profile_classification p LEFT JOIN selectscience_cell_review r
       ON r.member_id=p.member_id AND p.source='SelectScience'
    GROUP BY p.source,p.slug,p.member_id,p.vendor_id;
CREATE VIEW restored_provider_review AS
    SELECT cc.provider_id,cc.label,cc.previous_id,m.vendor_id,cc.structured_refs,cc.web_refs,
           CASE WHEN cc.previous_id<>m.vendor_id AND s.vendor_id IS NOT NULL THEN 'linked_to_listed'
                WHEN s.vendor_id IS NOT NULL THEN 'new_listing'
                WHEN sum(cc.structured_refs) OVER (PARTITION BY cc.previous_id)>0 THEN 'structured_reference'
                ELSE 'web_reference' END AS outcome
    FROM cellosaurus_coverage cc JOIN vd_provider p USING(provider_id)
    JOIN vendor_member m ON p.vendor_id=m.member_id LEFT JOIN cell_suppliers s ON m.vendor_id=s.vendor_id
    WHERE NOT cc.previously_listed;
