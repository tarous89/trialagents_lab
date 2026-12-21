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
4. Run search_vendors and follow next_offset. For gaps the host needs web search and page access. Substitute public catalogue terms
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

## Render HTTP backend

The separate [Render configuration](../render.yaml) builds a fresh reference database
from the repository and serves the same tools on /mcp. Use HTTPS with an
Authorization header containing Bearer followed by the private LAB_TOKEN.
The MCP endpoint is for one trusted integration and does
not provide end-user login, tenant separation, request persistence or sending.
Keep the token in the service and client secret stores. Never put it in a URL.

The prepare tool accepts country and currency codes from the buyer profile.
Configured LAB_COUNTRY and LAB_CURRENCY take precedence. The compatibility
glove_check tool reads two fixed UK supplier pages for one specific medium
glove listing. It returns null on missing evidence. All products support search_vendors and verify_pages.

With the service running, execute the following from the same environment with
PORT, LAB_TOKEN and LAB_VENDOR_DB set. The optional live check makes read-only
GET requests to the supplier. It never submits forms or sends messages.

```sh
python lab_http.py --live
```

## Public buyer preview

The public site serves GET / and POST /lab-api alongside the /healthz probe.
The shared web gateway routes only the Lab homepage and buyer API to this service.
It does not forward account cookies or MCP credentials. Do not enter private
or confidential information. The page keeps drafts in memory until reload.
It supports product search, basic field extraction, buyer edits, anonymous
previews and paginated vendor leads. Some product types require manual review.
The vendor list offers individual checks and a cancellable Check all vendors queue across pages. The UK glove example also checks
one pack price and sales address, with up to 60 seconds of reuse per process.
No order or quote submission route exists.

The existing Render service is managed directly. Do not create a duplicate
from the blueprint. For clean builds install lab-build.txt and set
LAB_BUILD_SQLITE=bundled for the snapshot command. Keep integrity checks on.

## Catalogue and contact checks

Use search_vendors with product_id and country. Follow next_offset until null,
or supply a specific vendor_id. Optional public terms, SKU and pack narrow
matching. Check up to six vendors per call. Only fixed product labels enter
vendor search forms, always via GET. Each check starts from the product evidence
and contact records, inspects public pages and follows a limited number of
same-site links. Pages may be reused for 60 seconds. Nothing is sent to inboxes,
shopping carts or contact forms. Check all vendors runs in the open browser tab.

For incomplete results use the returned searches with host web search. Supply
the official URL to verify_pages. Domains without an established identity need
manual review. Unsupported hosts, scripts, blocked pages, missing markup and
sign-in prices may yield no evidence. Only a scoped SKU, explicit pack and
matching eligible region can promote a single structured offer to price.
Listings are possible prices for review. Contacts indicate a published role
address or form, never mailbox deliverability or delivery eligibility. Keep
source URLs and times. The live checks do not modify the vendor dictionary.
