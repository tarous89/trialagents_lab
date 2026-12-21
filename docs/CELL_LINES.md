# Cell-line form and dictionary integration

New requests use version 3. The builder adds an [optional supplier comment](../quote_comment.py) to the [v2 blocks](../cell_lines/v2/templates.json). Screen each item and panel component separately. Start with one sentence and choose one template per product. The goal is a useful first supplier reply. Ask only for missing details that affect identity, eligibility, price, shipping or terms. The Python reference builds a preview. Live application wiring, seller checks, buyer approval and sending remain separate.

The [shared product index](VENDOR_PRODUCTS.md) groups `cell_line`, `primary_cell`, `custom_cell_line` and `derived_cell` under Cells. The six intake templates describe the request. Choose a product using the confirmed deliverable and evaluate each panel component separately. A provider reference alone remains a discovery lead. No new automated route is enabled for differentiated models.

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

Use `python -m cell_lines.build build/legacy.sqlite --version 1` for a v1 seed. On shared databases use `cell_lines.build.install(db, version=3)` to add six definitions alongside pinned versions and antibody templates. The installer skips identical definitions and rolls back on a conflict. Pin each item to (template_id, version). Keep v1 and v2 for existing revisions and create a new version for any future field or rule change.

## Choose a template

| Subtype | Enough for an initial inquiry | Clarify when relevant |
|---|---|---|
| established | Exact line name, alias or accession | Preserve a named clone or subline and resolve the exact variant. |
| catalog_derivative | Exact existing derivative | A parent alone is insufficient. Require distinct references for both controls if both are requested. |
| pluripotent_stem | Exact existing line | Check any supplied type against the registry. Keep agreement status internal. |
| hybridoma | Exact cell line | Verify any separate clone designation. Route antibody-only inquiries to the antibody workflow. |
| primary_cells | Cell type, species and tissue | Ask for donor or pool counts only when the allocation or matching requires them. |
| panel | Reviewed catalog panel or a list of products | Require two distinct components for a matched pair. Count a standalone catalog panel once. |

A catalog owner and exact code can replace the product description on all six paths after independent listing review. Verify both identifiers if a buyer also names a line. Never substitute another product or infer permissions. Hold custom work, uncertain scope and conflicting evidence for review.

## One-sentence intake

```python
from cell_lines.intake import draft, schema

# Offline example with a synthetic match already reviewed by the application.
context = {
    "app_data.organization.country": "DE",
    "app_data.item.id": "line-1",
    "vendor_catalog.subtype": "established",
    "vendor_catalog.catalog_owner": "Example",
    "vendor_catalog.catalog_id": "0001-A",
    "vendor_catalog.review": "confirmed",
}
args = {"subtype": "established", "catalog_owner": "Example", "catalog_id": "0001-A"}
result = draft("Please quote Example 0001-A.", context, extracted=args)
assert result["status"] == "preview"
```

1. Use [intake.py](../cell_lines/intake.py) with ChatGPT tool arguments. `schema()` exposes only buyer fields, routing, anonymity and panel components. Omit unstated answers or use null. Strict structured output requires every schema key, with null for unspecified optional values. Alternatively supply `client` and `model` in place of `extracted` for an explicit Responses call. That path sends the input sentence with storage disabled. Keep profiles and catalog data local. Apply application consent and input screening before a model call.
2. Normalize only known labels and [aliases](../cell_lines/v2/dictionary.json). Use a read-only SQLite connection as `db` for identity lookup. Rebuild trusted context for every edit. Retain item IDs between edits. Store buyer input privately and keep effective values, origins, primary accession and registry release with each revision.
3. Return `clarify` for specific buyer questions, `review` for unresolved checks or unsupported scope, and `preview` for a draft ready for buyer review. Revalidate after every answer. A valid draft gives no authority to contact sellers.

## Metadata and validation

Render Product, Quantity & options and Quote as sections of one request. Keep optional controls collapsed. Expanded fields include key, label, scope, stage, level, source, source kind, population, AI instruction, rule, control, placeholder and disclosure flag. Use the specified choices, suggestions, custom entry policy and targeted question where present. Read the effective source from `origins`.

- `required_if` activates a required field. `visible_if` controls visibility. `require_when` makes an otherwise optional field mandatory under a condition. `paired_with` requires both halves together. Prune hidden values before validation. Check new extraction for misplaced constraints.
- Respect type, pattern, bounds, conditional minima, distinct choices and reference counts. Apply `derive_if_missing` only from explicit dependencies. Preserve zero where allowed. Check passage ranges, threshold basis and date order. Never derive donor count from vial count.
- A partial draft can omit the amount. The web and MCP preview require a quantity and unit or a count of complete sets for panels. Specify units per pack for packs and confirm delivery country. Keep explicit lot, quality, document, delivery and commercial requirements. Alternatives require buyer intent. Default to complete panels.
- For grouped requests supply `components` with individual subtypes and per-set amounts. Use trusted `component_contexts` in matching order for item-specific reviews, checks and selections. Resolve same-donor links only between compatible primary items. A matched pair can identify its sole peer. Show public line numbers in the preview. Keep internal IDs private. Save shared answers once and avoid double counting components or bundled prices.

## Sources and review

| Trusted source | Responsibility |
|---|---|
| `cellosaurus` | Resolve name, synonym, current or historical accession or RRID. Map ID, AC, OX, CA and HI to name, primary accession, all species, category and parent references. Skip direct lookup for primary specifications and panels. |
| `user_selection` | Confirm a candidate with `selected_accession`, related items with `linked_item_ids` or eligibility country with `country`. |
| `app_data` | Supply item IDs, request settings, country, optional currency and reply deadline. Set `app_data.item.checks` only for applicable seller or policy requirements from intended_use, third_party_access and format. Keep panel format checks on components. |
| `vendor_catalog` | Require confirmed review scoped to subtype, catalog_owner and catalog_id. Verify any supplied variant, clone, stem type or primary descriptors against the listing and require the matching cellosaurus_id when a line is also resolved. Reset review on product changes. |
| Profile | Read saved names only for a named preview from `app_data.organization.sender_name` and `user_data.name`. |

Use the [Cellosaurus field definitions](https://api.cellosaurus.org/api-fields) and [coverage FAQ](https://www.cellosaurus.org/faq). Match with case folding and whitespace normalization while preserving punctuation. Only unique unflagged matches or confirmed candidates can prefill. Keep conflicts, caution flags, unavailable dictionaries and unsupported listings out of previews. Identity and provider evidence alone cannot establish availability, licensing, price or delivery eligibility.

## Privacy and approval

Default `app_data.request.identity_mode` to `trialagents_intermediary`. Explicit anonymity overrides a named preference. Only trusted `named_buyer` selection can add the two saved names. Keep destination country internal for eligibility. Exclude billing and delivery addresses, postal details, phone, email, tax and account fields. New projections of v1 drafts also exclude location fields. Keep frozen historical submissions unchanged.

Use only the validated `preview` for disclosure review. Never forward the full result, original sentence, internal notes, private lot references, IDs or profile. The free-text screen catches common leaks and is incomplete. Review free text, supplier-specific references and attachments separately before disclosure. Check current seller eligibility, rights and delivery per item and destination. Use [runtime.py](../cell_lines/runtime.py) to validate the specification before locking and the entire request again at preview. Bind explicit buyer approval to the revision hash, recipients, sender mode and exact disclosures. Any change invalidates affected approvals. Freeze approved revisions for supplier responses and comparisons.
