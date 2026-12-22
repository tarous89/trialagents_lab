# Public plugin release blockers

Checked 22 December 2026 against [Lab #16](https://github.com/tarous89/trialagents_lab/pull/16) and the [public plugin scope](README.md). Hold both submissions. Record evidence separately for each host in the [review kit](REVIEW.md). A passing package test alone cannot clear these gates.

| Gate | Finding | Evidence required to close |
| --- | --- | --- |
| OpenAI category | Corrected to **Education & Research** in the candidate manifest. | Keep the local assertion and confirm the final directory validation. |
| Public pages | All five signed-out GETs returned HTTP 404 and JSON. | Publish all five on the Lab domain. Pass the page check and manually inspect the rendered content, links and support path. |
| Intent and batching | Package instructions and scope corrected. Public handlers and panels are pending. | Demonstrate a passive open, a deliberate request, bounded continuation, stop and denied follow-up in each real host. |
| Reviewer workflow | Separate from the eight review cases. See [Reviewer workflow](#reviewer-workflow). No dedicated environment or credentials provided by this PR. | Exercise the full isolated flow with working standard accounts and record the result. |
| Claude publisher status | [Intel’s repository](https://github.com/tarous89/intel_mcp/blob/main/AGENTS.md) still records the Claude 0.1.11 appeal opened 11 December. No dated resolution verified. | Before Claude submission, record a dated portal decision or publisher confirmation that a new Lab listing can be submitted. Leave the appealed package and branch untouched. This record establishes no OpenAI restriction or definitive ban on new listings. |

## Signed-out pages

Stage these first-party routes through the shared Intel service. The [Lab handler](../../shared/route.js) currently allowlists a limited set of paths. Expose only the public content without login, account data, provider setup or database mutation. Check routing on the custom domain. Do not serve the generic login page with status 200.

| Route | Required content |
| --- | --- |
| /about | Lab identity, publisher, scope, limitations, availability by host, how approval works and how to get help. |
| /connectors | Supported connection and disconnect steps, requested access, what leaves Lab, explicit checks, pause and resume, troubleshooting and revocation. |
| /support | Working contact channel for product and security issues, corrections, account deletion and vendor removal or opt-out. |
| /privacy | Actual operator and recipients, purposes, saved projects and form details, identifiers, public business inboxes, research providers, requests, replies, files, usage and logs. Explain anonymous mode and vendor disclosures. State retention and deletion for each class, backups, user controls and contact procedure. |
| /terms | Operator-approved conditions covering authorized use, supplier content, indicative prices, staff review, communications, restrictions and responsibility for purchases. |

The [workspace store](../../shared/projects.mjs) currently has no automatic expiry. The browser keeps pending edits in tab storage until sync. A 30-minute review snapshot and a 24-hour search window do not describe draft retention. Verify actual deletion behavior and operator-approved terms before publication.

Run `python3 shared/check_plugin_pages.py` from the repository root. Require HTTPS, status 200, HTML, Lab branding and distinct pages. A human must still verify the content, support channel and navigation in a fresh signed-out browser.

## Request check before sending

There is no separate hazard screening before vendor discovery or price checks. TrialAgents checks every quote request before it is sent to vendors. The [existing release flow](../../shared/outreach.mjs) validates the product, destination, recipients, deadline and quota, then requires a staff decision. Staff see a private rule-based advisory note in the approval email, which is guidance for staff and never clearance. Keep this flow unchanged for both plugins. Staff can decline any request, and a declined request sends nothing.

Use this wording for buyers: “TrialAgents checks every quote request before it is sent to vendors.” Do not claim automated safety screening or certification. Follow-ups are not covered by this check. They go directly to a vendor already contacted for that quote after the buyer confirms.

## Reviewer workflow

Provision separate standard OAuth reviewer identities with synthetic data only. Test a fresh sign-in using credentials supplied privately in the portal, without access to an employee phone, mailbox or one-time code. Keep production authentication intact. A reviewer must never have staff credentials. Use the same application and validation paths with a server-controlled isolated tenant, capture-only mail transport and synthetic staff and vendor events. Deny external delivery if capture is unavailable. Never accept a client switch into reviewer mode.

1. Provide **Example quote** (LAB-101) on first login. Verify the ordinary project screens and three saved replies. Test archive, reload, restore and cross-host continuity without duplication. Example checks read only the five built-in listings. Direct submission must fail.
2. Separately seed a resettable **Reviewer glove request** for 12 boxes destined for Germany with fictional business contacts, complete fields and no real recipients. Mark it as test data. Let the reviewer edit, save, reopen and inspect anonymous disclosure.
3. The reviewer opens the preview and explicitly submits in the panel. Show pending staff review. Record the internal notice in the capture mailbox. Neither the model nor reviewer can grant release.
4. A separate automated test staff actor records approval through the normal guarded path shortly after submission, so a reviewer never waits for a person. Capture one message per unique inbox. Inject a labeled simulated vendor reply through the normal test ingestion path and capture the buyer notice. Show delivery and the reply in Quotes. Provide a read-only test receipt without exposing staff links.
5. Retry the same batch, verify no duplicate, then reset only the isolated fixture. Verify zero live messages, billing activity or production writes. Record the flow in each host with credentials redacted.

## Policy references

- [OpenAI submission validation](https://developers.openai.com/plugins/deploy/submission-errors) specifies the accepted category values, remote listing URLs, five positive and three negative cases, credentials and recording.
- [OpenAI plugin guidelines](https://developers.openai.com/plugins/plugin-guidelines) cover demo account access and published privacy disclosures.
- [Anthropic Software Directory Policy](https://support.claude.com/en/articles/13145358-anthropic-software-directory-policy) sections 2 and 3 cover user intent, a standard test account, examples and resource rights. Verify rights to any external content before enabling research. Intent alone does not grant those rights.
- The ten-row batch default, five distinct pages, isolated mail capture and the reviewer login design are Lab implementation choices. No blanket prohibition on all requested automation or general requirement to disable account security is inferred.
