# Public reference indexes

The search service reads two public projections and builds local read-only full-text indexes during packaging. Lab accounts, drafts, vendors, decisions and usage remain in Postgres. Reference hits do not verify commercial availability or trigger email.

- The Antibody Registry (RRID:SCR_006397), [CC0 export](https://www.antibodyregistry.org/download), 20 December 2026. The 2,924,896 unique records use antibody name, supplier, catalogue number and RRID only. The ref.* files together form a single XZ stream of tab-separated rows ordered by supplier, antibody name, code and identifier. See antibodies/release-2026-12-20.json for the source hash.
- [Cellosaurus](https://www.cellosaurus.org/), SIB Swiss Institute of Bioinformatics, release 57.0, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The cell.00 file contains 105,701 selected provider references from the catalogue described in docs/CATALOG.md. The projection joins cell name, provider, catalogue number and accession, normalizes whitespace and sorts by provider and accession. It excludes other identity data. This is a modified extraction. No endorsement is implied.

Directory links are separate. The builder groups SelectScience sitemap links by product aliases. Buyers should check the linked page. Some products have supplier listings only. Inquiries preserve the supplied reference and ask vendors to confirm it. Do not treat unknown or incomplete inventory as a negative result.
