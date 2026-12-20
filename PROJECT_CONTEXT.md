# TrialAgents Lab

This repository owns the Lab quote workflow, product templates and offline reference data. Follow [product rules](CLAUDE.md) and [implementation scope](docs/IMPLEMENTATION_SCOPE.md). Treat design fixtures as examples.

- [Antibody requests](docs/ANTIBODIES.md) use [v2 templates](antibodies/v2/templates.json) for one-sentence quotes. Retain v1 on existing revisions. Registry identities are read-only. Availability is per seller, SKU, pack and country in the vendor database. Use profile names only in named previews. Country is internal and addresses are excluded. The intake and optional model adapter require live application integration.
- [Cell-line requests](docs/CELL_LINES.md) use [six v2 templates](cell_lines/v2/templates.json) for one-sentence quotes. Keep existing revisions pinned to v1. Cellosaurus identities and [provider evidence](docs/CATALOG.md) stay separate from verified listings. Ask only for missing product decisions or applicable supplier checks. Default to anonymous previews, keep country internal and include only saved names when named. The reference intake still needs live application integration.
- [Product quote forms](docs/PRODUCT_FORMS.md) add [40 v2 definitions](product_forms/v2/templates.json) in 11 shared groups. Use the product ID to choose a form. Keep service pricing indicative unless renewing an existing quote. The offline draft requires live integration and separate supplier checks.
- The [unified product index](docs/VENDOR_PRODUCTS.md) groups 46 products into nine categories. Resolve exact names and aliases with `product_index.resolve_product`. A template alone never enables outreach. Match by product ID using `vendor_products`. Keep `category_leads` in discovery.
- The [vendor dictionary](docs/VENDORS.md) supports seller resolution and delivery checks. Verify current item and destination eligibility before selection and dispatch. Only the buyer can approve a batch.

Keep raw exports and generated SQLite snapshots outside Git. Run `python -m unittest discover -s tests -v` from the repository root.
