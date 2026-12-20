# TrialAgents Lab

This repository owns the Lab quote workflow, product templates and offline reference data. Follow [product rules](CLAUDE.md) and [implementation scope](docs/IMPLEMENTATION_SCOPE.md). Treat design fixtures as examples.

- [Antibody requests](docs/ANTIBODIES.md) use [v2 templates](antibodies/v2/templates.json) for one-sentence quotes. Retain v1 on existing revisions. Registry identities are read-only. Availability is per seller, SKU, pack and country in the vendor database. Use profile names only in named previews. Country is internal and addresses are excluded. The intake and optional model adapter require live application integration.
- [Cell-line identity](docs/CELL_LINES.md) and [provider evidence](docs/CATALOG.md) are separate from approved offers.
- The [vendor dictionary](docs/VENDORS.md) supports seller resolution and delivery checks. Verify current item and destination eligibility before selection and dispatch. Only the buyer can approve a batch.

Keep raw exports and generated SQLite snapshots outside Git. Run `python -m unittest discover -s tests -v` from the repository root.
