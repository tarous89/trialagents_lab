# TrialAgents Lab

This repository owns the Lab quote workflow, product templates and offline reference data. Follow [product rules](CLAUDE.md) and [implementation scope](docs/IMPLEMENTATION_SCOPE.md). Treat design fixtures as examples.

- [Antibody requests](docs/ANTIBODIES.md) use a separate read-only SQLite index for CC0 identity references. [V1 templates](antibodies/v1/templates.json) cover exact catalog products and primary or secondary specifications. The offline builder and validator support the six-column weekly export. Live form integration and seller qualification remain pending. Richer commercial metadata requires separate rights.
- [Cell-line identity](docs/CELL_LINES.md) and [provider evidence](docs/CATALOG.md) are separate from approved offers.
- The [vendor dictionary](docs/VENDORS.md) supports seller resolution and delivery checks. Verify current item and destination eligibility before selection and dispatch. Only the buyer can approve a batch.

Keep raw exports and generated SQLite snapshots outside Git. Run `python -m unittest discover -s tests -v` from the repository root.
