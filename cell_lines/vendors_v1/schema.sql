-- Additive, empty on first installation. All imported facts are discovery evidence.
CREATE TABLE vd_release(version TEXT PRIMARY KEY, checked_on TEXT NOT NULL, digest TEXT NOT NULL);
CREATE TABLE vd_country(code TEXT PRIMARY KEY CHECK(length(code)=2), name TEXT NOT NULL);
CREATE TABLE vd_vendor(
    id TEXT PRIMARY KEY, display_name TEXT NOT NULL, review_group TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('provider','lead','channel','facility'))
);
CREATE TABLE vd_alias(
    vendor_id TEXT REFERENCES vd_vendor, name TEXT NOT NULL, lookup_key TEXT NOT NULL,
    PRIMARY KEY(vendor_id,name)
) WITHOUT ROWID;
CREATE INDEX vd_lookup ON vd_alias(lookup_key);
CREATE TABLE vd_provider(
    provider_id TEXT PRIMARY KEY, vendor_id TEXT NOT NULL REFERENCES vd_vendor,
    origin TEXT NOT NULL CHECK(origin IN ('Cellosaurus','New')), note TEXT
);
CREATE INDEX vd_backlink ON vd_provider(vendor_id);
CREATE TABLE vd_evidence(
    id INTEGER PRIMARY KEY, source TEXT NOT NULL, url TEXT NOT NULL,
    checked_on TEXT NOT NULL, UNIQUE(source,url,checked_on)
);
CREATE TABLE vd_profile(
    vendor_id TEXT REFERENCES vd_vendor, evidence_id INTEGER REFERENCES vd_evidence,
    PRIMARY KEY(vendor_id,evidence_id)
) WITHOUT ROWID;
CREATE TABLE vd_domain(
    vendor_id TEXT REFERENCES vd_vendor, host TEXT NOT NULL, evidence_id INTEGER REFERENCES vd_evidence,
    PRIMARY KEY(vendor_id,host,evidence_id)
) WITHOUT ROWID;
CREATE TABLE vd_capability(
    vendor_id TEXT REFERENCES vd_vendor,
    capability TEXT NOT NULL CHECK(capability IN ('catalog','primary','custom','production','distribution')),
    finding TEXT NOT NULL CHECK(finding IN ('candidate','review','deferred')),
    detail TEXT, evidence_id INTEGER NOT NULL REFERENCES vd_evidence, check_method TEXT NOT NULL,
    PRIMARY KEY(vendor_id,capability,evidence_id)
) WITHOUT ROWID;
CREATE TABLE vd_facility(
    vendor_id TEXT REFERENCES vd_vendor, institution TEXT NOT NULL, country TEXT NOT NULL REFERENCES vd_country,
    access TEXT NOT NULL CHECK(access IN ('external_listed','internal','unknown')),
    service_listed INTEGER NOT NULL CHECK(service_listed IN (0,1)), evidence_id INTEGER REFERENCES vd_evidence,
    PRIMARY KEY(vendor_id,evidence_id)
) WITHOUT ROWID;
CREATE TABLE vd_site(
    vendor_id TEXT REFERENCES vd_vendor, kind TEXT CHECK(kind IN ('contact','dispatch','network')),
    place TEXT NOT NULL, country TEXT REFERENCES vd_country, scope TEXT, evidence_id INTEGER REFERENCES vd_evidence,
    PRIMARY KEY(vendor_id,kind,place,evidence_id)
) WITHOUT ROWID;
CREATE TABLE vd_policy(
    id INTEGER PRIMARY KEY, vendor_id TEXT NOT NULL REFERENCES vd_vendor,
    channel TEXT NOT NULL CHECK(channel IN ('direct','inquiry','portal','optional','required','exclusive','referral','preferred','listed','buyer_arranges','review')),
    territory_label TEXT NOT NULL, product_scope TEXT NOT NULL, qualification TEXT NOT NULL,
    evidence_id INTEGER NOT NULL REFERENCES vd_evidence
);
CREATE TABLE vd_policy_country(
    policy_id INTEGER REFERENCES vd_policy, country TEXT REFERENCES vd_country,
    PRIMARY KEY(policy_id,country)
) WITHOUT ROWID;
CREATE TABLE vd_route(
    id INTEGER PRIMARY KEY, source_id TEXT NOT NULL REFERENCES vd_vendor,
    seller_id TEXT NOT NULL REFERENCES vd_vendor, listed_name TEXT NOT NULL,
    relationship TEXT NOT NULL CHECK(relationship IN ('directory','required','exclusive','non_exclusive','office','affiliate','service_only')),
    territory_label TEXT NOT NULL, evidence_id INTEGER NOT NULL REFERENCES vd_evidence,
    UNIQUE(source_id,seller_id,listed_name,territory_label,evidence_id)
);
CREATE TABLE vd_route_country(
    route_id INTEGER REFERENCES vd_route, country TEXT REFERENCES vd_country,
    PRIMARY KEY(route_id,country)
) WITHOUT ROWID;
CREATE TABLE vd_freight(
    vendor_id TEXT REFERENCES vd_vendor, country TEXT REFERENCES vd_country,
    positive_rate_listed INTEGER NOT NULL CHECK(positive_rate_listed IN (0,1)), evidence_id INTEGER NOT NULL REFERENCES vd_evidence,
    PRIMARY KEY(vendor_id,country)
) WITHOUT ROWID;
CREATE TABLE vd_identity_review(
    pair TEXT PRIMARY KEY, reason TEXT NOT NULL, evidence_id INTEGER NOT NULL REFERENCES vd_evidence
);
CREATE INDEX vd_territory ON vd_route_country(country);
CREATE INDEX vd_coverage ON vd_policy_country(country);
CREATE INDEX vd_supplier ON vd_route(source_id,seller_id);
CREATE INDEX vd_seller ON vd_route(seller_id);
CREATE INDEX vd_policy_for ON vd_policy(vendor_id);
CREATE VIEW vd_priority AS
WITH sources AS (
 SELECT DISTINCT p.vendor_id,e.source FROM vd_profile p JOIN vd_evidence e ON e.id=p.evidence_id
 WHERE e.source IN ('SelectScience','Scientist.com','Cellosaurus','CorEuStem')
), flags AS (
 SELECT vendor_id, max(source='SelectScience') AS ss, max(source='Scientist.com') AS sci,
        max(source IN ('Cellosaurus','CorEuStem')) AS registry, count(*) AS platforms
 FROM sources GROUP BY vendor_id
)
SELECT v.*,coalesce(ss,0) AS selectscience,coalesce(sci,0) AS scientist,
       coalesce(platforms,0) AS platforms,
       CASE WHEN ss AND sci THEN 1 WHEN ss AND registry THEN 2
            WHEN platforms>=2 THEN 3 ELSE 4 END AS tier,
       EXISTS(SELECT 1 FROM vd_policy p WHERE p.vendor_id=v.id) AS policy_found
FROM vd_vendor v LEFT JOIN flags ON v.id=flags.vendor_id;
CREATE VIEW vd_shipping_review AS
SELECT id,display_name,kind,tier,policy_found,
       CASE WHEN policy_found THEN 'check_scope' ELSE 'find_policy' END AS next_step
FROM vd_priority;
-- A regional restriction can prevent an incorrect match. Geography never verifies delivery.
CREATE TABLE vd_route_guard(
    route_id INTEGER REFERENCES vd_route, country TEXT REFERENCES vd_country,
    region TEXT NOT NULL, evidence_id INTEGER NOT NULL REFERENCES vd_evidence,
    PRIMARY KEY(route_id,country)
) WITHOUT ROWID;
