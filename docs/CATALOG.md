# Cellosaurus provider index

Phase 1 adds provider names, catalog references and links to the existing SQLite identity database. The source is Cellosaurus release 57.0 from 22 October 2026. A provider may be a research collection, bank, distributor or commercial supplier. Different source labels can represent the same organization.

For the next phase, install the [normalized vendor dictionary](VENDORS.md) alongside this index. Join on the original provider ID. Never derive selectable vendors or shipping eligibility from a catalog reference.

## Reproduce the seed

Use Python 3.11+ with SQLite JSON support. From the repository root, use a fresh output path. Skip the build command if you have the matching [identity seed](CELL_LINES.md). The catalog command updates that seed in a single transaction. Use a copy if you need the earlier version.

```sh
mkdir -p build
curl -fL https://ftp.expasy.org/databases/cellosaurus/cellosaurus.txt -o build/cellosaurus.txt
curl -fL https://ftp.expasy.org/databases/cellosaurus/cellosaurus.xml -o build/cellosaurus.xml
curl -fL https://ftp.expasy.org/databases/cellosaurus/cellosaurus_xrefs.txt -o build/cellosaurus_xrefs.txt
python -m cell_lines.build build/reference.sqlite --release build/cellosaurus.txt
python -m cell_lines.catalog build/reference.sqlite build/cellosaurus.txt build/cellosaurus.xml build/cellosaurus_xrefs.txt
python -m unittest discover -s tests -v
```

The [importer](../cell_lines/catalog.py) checks SHA-256 digests, the identity release, every primary accession, expected source and output counts, integrity and foreign keys. A repeat on the same installed release returns stored counts. A failed import rolls back. The three URLs track the current release. If they change, obtain the pinned snapshot or review the new release, provider rules, totals and digests before updating the pins. Build a separate database, review additions and removals, and switch snapshots atomically. Keep previously approved requests pinned to their original evidence.

## Source and coverage

| Release 57.0 | Count |
|---|---:|
| Top-level provider cross-references | 119,035 |
| Removed as discontinued or probably discontinued in XML | 13,328 |
| Additional removals from text notices | 6 |
| Retained structured catalog references | 105,701 |
| Possible detail links / search links / no link | 85,679 / 14,614 / 5,408 |
| Separate provider web pages before filtering | 6,330 |
| Archived links / additional discontinued pages removed | 488 / 110 |
| Retained provider web pages | 5,732 |
| Distinct provider labels across both sources | 225 |
| Cell identities with structured references / either source | 97,768 / 102,183 |

Use only the entry's own provider xrefs. Exclude nested references to other resources. Apply both XML flags and text discontinuation notices at accession, provider and reference level. Preserve other references from the same provider. Map legacy institution names for discontinuation checks only. Omit archive URLs. No availability, territory, contact or price checks run during import.

- `catalog_provider` uses the source label as its key. The 59 structured sources use names and websites from the cross-reference directory when available. Additional labels come from provider web pages. Resolve legal entities separately before counting eligible vendors.
- `catalog_reference` stores a row per accession, provider and original reference. Keep numbers as text to preserve leading zeroes. For AddexBio the part before the slash is the catalog number. Retain the combined value for provenance. A missing URL stays null.
- `catalog_web_page` preserves supplemental URLs and optional specifiers. A specifier can be a code, description or range. It is never automatically asserted as a catalog number. The same product may have several links.
- `catalog_candidate` combines evidence rows. Its row count is neither a vendor count nor a count of distinct products. Link kinds are `detail_candidate`, `search`, `missing` and `provider_page`. Classification is based on source URL rules, without visiting the links.
- `catalog_release` records attribution, checksums and audit totals. The text digest is in `registry_release`. No provider is promoted to the application's verified Vendor or CatalogListing tables at import time.

## Web and MCP contract

After eligibility and identity checks, call `cell_lines.catalog.evidence(db, accession)` on a read-only connection with the resolved primary accession. Run it per eligible panel component. Never infer primary-cell providers from an established line. For missing, conflicting, restricted or flagged identities pause for review. Keep manual and custom cases in the existing review workflow.

| Status | Interface behavior |
|---|---|
| unavailable | Seed lacks a provider index. Report unavailable coverage. |
| review | Identity is absent or flagged. Return no providers. |
| no_evidence | No indexed sources for this identity. Leave availability and need for customization unknown. |
| candidates | Group evidence per provider label. Show the Cellosaurus release date, source reference and link kind. Mark items as unverified. |

In Step 2 present these sources separately from verified offers. Use “Possible product page”, “Search catalog” and “Provider page” as appropriate. Never invent a URL or treat a catalog search as a verified listing. A release date is not a vendor check date. The server must reject attempts to select or send to an unverified source, even if a client supplies its ID. No automated contact, remote form submission or page retrieval is part of this importer.

Future verification must establish the actual vendor, exact item and format, region, rights, authorized contact channel and current evidence. Only a verified listing may populate `vendor_catalog.product_url` or validate a buyer-supplied catalog number. Keep the requested format separate. Never replace the buyer's selection with another listing. The same batch approval and eligibility rules remain in force.

Credit [Cellosaurus](https://www.cellosaurus.org/), SIB Swiss Institute of Bioinformatics, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Show this credit and identify the filtering and link classification in displays and exports. Vendor websites and their contents have separate terms.
