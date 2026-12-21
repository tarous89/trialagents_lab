# Lab assistant connection

Run the read-only local server in a private environment with Python 3.12 and the
enriched SQLite snapshot. Keep the database outside the repository. The server
uses standard input and output and opens no network listener.

```sh
python -m pip install mcp==1.29.0
export LAB_VENDOR_DB=/absolute/private/path/TrialAgentsLab-Vendors.sqlite
python -m unittest discover -s tests -p test_lab_mcp.py
python lab_mcp.py
```

For a local MCP client use the environment's Python executable as the command,
the absolute path to lab_mcp.py as its argument and LAB_VENDOR_DB as an environment
variable. Supply LAB_COUNTRY and LAB_CURRENCY from the buyer profile for each
isolated process. Never share a profile across organizations.

1. Call identify with the buyer sentence. Use the menu for synonyms, ambiguous
   matches or multiple items. Confirm one product per draft.
2. Call form and follow the returned extraction instructions. The host assistant
   supplies structured buyer answers to prepare. Preserve missing fields, ask the
   returned questions and resubmit the complete answers. Only draft.preview
   contains supplier-facing fields. Custom cell lines and differentiated models
   support count and indicative pricing only, with manual review. Registry data
   is not bundled. Unresolved identities require separate verification.
3. Use shortlist with next_offset or vendor_id. Ranking favors searchable records,
   source count and commercial routes. Product-level evidence alone does not
   establish an exact match, regional supply or recipient eligibility.
4. The host needs web search and page access. Substitute public catalogue terms
   into search_pattern. Inspect the official product page, isolate one variant,
   and call review_listing with the observed fields. Preserve source, market,
   SKU, pack and time. Only set exact for an explicit single pack price.
   No confirmed price means price on request. The tool checks assistant-provided
   evidence and does not fetch or authenticate pages. Never infer stock or
   landed cost. Check regional routes, shared inboxes and cross-domain contacts
   on current official pages. Unresolved contacts stay pending.
5. Nothing is dispatched. The local adapter has no durable buyer records, hosted
   transport, authentication, approval or outbound sender. A hosted app must
   provide these separately and bind approval to the reviewed revision and recipients.
