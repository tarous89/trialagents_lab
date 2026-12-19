# Cell-line form and dictionary integration

The repo currently contains design canvases, scope and a Python reference implementation. The SQLite database is a portable seed, independent of production storage. The functions here perform no network calls, eligibility decisions, vendor matching or sending. Use the same contract in the web and MCP handlers.

## Build and verify

Use Python 3.11+ with SQLite JSON support. From the repository root, choose unused database filenames. The build will not replace an existing database.

```sh
python -m unittest discover -s tests -v
python -m cell_lines.build build/forms.sqlite --export build/forms
curl -fL https://ftp.expasy.org/databases/cellosaurus/cellosaurus.txt -o cellosaurus.txt
python -m cell_lines.build build/reference.sqlite --release cellosaurus.txt --export build/expanded
```

For provider records and links, [run the catalog migration](CATALOG.md) on the identity seed. The first build works offline. The second verifies release 57.0, its SHA-256 and 169,026 identities. If the current download advances, use a matching archived file or review the new release, counts and checksum before revising the pins in [registry.py](../cell_lines/registry.py). Do not disable validation. Rebuild separately, check the diff and retain the prior index for old requests.

Credit **Cellosaurus, SIB Swiss Institute of Bioinformatics**, [release notes](https://www.cellosaurus.org/cellosaurus_relnotes.txt), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The index selects identity fields, normalizes lookup keys and records caution flags. Show the attribution, changes and license link with registry-derived results and exports. The license does not cover separate vendor catalogs.

## Select a template

Keep the existing product ID `cell`. The [manifest](../cell_lines/v1/templates.json) selects reusable JSON blocks. Use the expanded records from `template_version.definition` or the JSON export, never a subtype file alone. The six records each include all applicable common fields and inline evidence fields.

| Template ID | When to use it | Distinction |
|---|---|---|
| cell.established | Existing named line | Confirm the variant. Named clones or sublines need their own identifier. |
| cell.catalog_derivative | Existing derivative with an exact catalog or registry reference | A parent alone cannot identify the derivative. Controls require their own references and pricing. |
| cell.pluripotent_stem | Registered iPSC or embryonic stem line | Preserve the full bank reference and agreement status. |
| cell.hybridoma | Existing hybridoma cells | Confirm the clone and source. Route antibody-only requests separately. |
| cell.primary_cells | Catalog primary cells | No Cellosaurus lookup. Distinguish donor count, pools and allocation. |
| cell.panel | Catalog panel, matched pair or buyer list | Reference full component items in this request, never another panel. No panel-level registry lookup. |

Explicit buyer selection wins subject to identity checks. Suggest a subtype from the request and a compatible registry category. Hybridoma, Induced pluripotent stem cell and Embryonic stem cell have direct hints. A parent relationship alone does not establish a catalog derivative. For overlapping classifications, confirm which product the buyer wants. Never silently substitute the parent or an adjacent clone. Refer custom, restricted, hazardous or unclear cases for qualified review before any matching or outreach.

## Storage and request lifecycle

1. Seed one ProductCategory and six Templates. Import each expanded document under (template_id, version) as immutable JSON in TemplateVersion. Store a new version for any field or rule change, including edits to shared blocks. A repeated seed must skip identical definitions and reject a changed definition with the same key.
2. A draft pins versions per RequestItem. Save request-scoped answers once, item answers per line and evidence records inside each item. Merge the shared answers into each validation view. For sets, component quantities are per set. Count leaf items once even when referenced by a panel. Do not double count bundled prices.
3. On every edit rebuild from buyer answers and trusted context. Persist effective values and per-field provenance alongside the buyer's original input. For registry values keep the release and primary accession. Keep evidence status separate from document requests. Changing identity or subtype invalidates dependent selections, matches and previews.
4. Specification validation runs before locking. Preview validation includes both stages. A changed identity switch updates preview requirements without rewriting the locked specification. Bind approval to the revision hash and exact per-recipient disclosures, including attachments and sender mode. One confirmation covers the displayed batch. A changed disclosure or recipient list needs renewed approval for the changed scope.
5. Freeze the effective revision for the vendor page, offers and comparison. Never refresh a signed revision in place. Supplier answers belong to Quote and its revisions under [the app scope](IMPLEMENTATION_SCOPE.md#5-vendor-quote-page).

## Field contract

- `key` is the storage name within scope. `label`, `placeholder`, `section`, `level` and `rule` drive the design. Keep the four Step 1 sections. Group shared settings once and collapse optional details. The design's line, qty, docs, region, deadline, alts and budget correspond to original_name plus resolved identity, quantity plus unit, docs plus requirements, region, delivery_priority plus arrival_date, alternatives and budget.
- `population` has two values. **LLM** means buyer intent from a message or the same control in the web form. Store only explicitly supported values. **deterministic** means server-owned fields at the exact `source` path. Only fields declaring `fallback` accept an alternate buyer answer. The server never trusts LLM-supplied registry facts, permissions or app data.
- `required` is Required, Optional or Conditional. Evaluate `visible_if` and `required_if` against answers in that item plus shared values, or against the current nested evidence row. A false conditional hides the dependent field and removes its value. Predicates support all, any, in, contains, gt and present. Zero is present. Example — passage_rule=range requires both bounds, maximum only the upper bound. Recompute the active set after edits until stable. When active, Conditional gets the Required tag. Preferred is nonblocking.
- For progress count active required fields at the current stage, including required children of existing records. A parent list counts as present when nonempty. Show errors next to the exact field path. Include only active fields marked for sharing in the vendor specification. Budget is always private.
- Types one and many use the listed codes. Lists contain distinct nonempty strings, integers are whole numbers and records use the embedded fields. Dates use YYYY-MM-DD. Interpret the request date in the buyer's timezone. Validate actual ISO country and currency membership in the host app in addition to the reference format checks.
- `vendor_fields` returns the allowlisted specification for review. Separate sender and per-vendor details must go through disclosure approval. Never forward the full object, raw notes, unrelated supplier IDs, profile data or unreviewed attachments. A withheld-name quote is indicative only. If identification is required, pause and ask the buyer.

## Sources and deterministic prefill

| Source | Adapter responsibility |
|---|---|
| user_message | Extract explicit answers or use the buyer's clicked choices. Do not infer grade, quantities, usage rights or preferences. |
| user_data | The signed-in user's name and verified email from Settings. |
| app_data | Organization currency, region and sender name, stable item ID, leaf count, request identity switch and selected supplier IDs. Initialize the switch from Settings. Template subtype and fixed deliverable come from the manifest. |
| cellosaurus | Match a name, synonym, current or historical accession or RRID. Return ID as name, AC as accession, OX as all species, CA as registry category and HI as parent references when requested. Retain all species when multiple entries exist. |
| vendor_catalog | Optional. Use the provider index for discovery. A separately verified listing can supply a product URL and validate catalog IDs. Keep the buyer's requested format independent of the formats, packs, availability and terms offered by individual vendors. |

Use the [Cellosaurus field definitions](https://api.cellosaurus.org/api-fields) and [coverage FAQ](https://www.cellosaurus.org/faq). Lookup uses case folding and whitespace normalization, preserving punctuation. A unique unflagged match may prefill. Ambiguous results require selection from candidates. A conflicting selection, missing dictionary, unresolved identity or caution flag cannot pass as a verified result. An explicit manual label or SKU still needs separate verification. The [provider index](CATALOG.md) adds unverified catalog evidence separately from these identity facts.

## Reference adapter

```python
import json
import sqlite3
from cell_lines.runtime import prefill, validate_items

db = sqlite3.connect("file:build/reference.sqlite?mode=ro", uri=True)
template = json.loads(db.execute(
    "SELECT definition FROM template_version WHERE template_id=? AND version=?",
    ("cell.established", 1)).fetchone()[0])
answers = {"original_name": "MCF7", "identity_basis": "registry"}
context = {"app_data.item.id": "line-1", "app_data.request.item_count": 1,
           "app_data.organization.region": "Berlin", "app_data.organization.currency": "EUR"}
values, origins, lookup = prefill(template, answers, context, db)
assert lookup["status"] == "resolved" and values["cellosaurus_id"] == "CVCL_0031"
missing = validate_items([(template, values)], stage="specification")
db.close()
```

Receive context as a flat map of trusted dotted paths. Rebuild it on the server for each request. Preserve a buyer's explicit region or currency over the saved default. Reject conflicting registry and supplied stem types. Apply the disclosure and eligibility rules above independently of the missing-field list. The runtime validates form structure and cross-item references. Production handlers still need authorization, rights checks, conflicting-source review, catalog checks and final approval. No validation result can grant permission to send.
