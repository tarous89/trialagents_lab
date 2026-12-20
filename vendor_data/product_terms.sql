CREATE TABLE product_scope (
    product_id TEXT PRIMARY KEY REFERENCES products,
    definition TEXT NOT NULL CHECK(length(trim(definition))>0)
) WITHOUT ROWID;
CREATE TABLE product_alias (
    lookup_key TEXT PRIMARY KEY CHECK(length(lookup_key)>0),
    product_id TEXT NOT NULL REFERENCES products,
    name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('label','id','alias'))
) WITHOUT ROWID;
CREATE INDEX aliases_by_product ON product_alias(product_id);
CREATE TABLE legacy_product_category (
    old_code TEXT PRIMARY KEY REFERENCES product_type,
    category_id TEXT NOT NULL REFERENCES product_categories
) WITHOUT ROWID;
CREATE VIEW product_master AS
    SELECT p.product_id,p.label,p.category_id,c.label AS category,
           s.definition,coalesce(a.aliases,'') AS aliases,n.listed,n.lead_only,n.identified
    FROM products p JOIN product_categories c USING(category_id)
    JOIN product_scope s USING(product_id) JOIN product_counts n USING(product_id)
    LEFT JOIN (SELECT product_id,group_concat(name,' | ') AS aliases FROM
       (SELECT product_id,name FROM product_alias WHERE kind='alias' ORDER BY product_id,name)
       GROUP BY product_id) a USING(product_id)
    ORDER BY c.position,p.position;
