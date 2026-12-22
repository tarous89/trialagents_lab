# TrialAgents Lab for ChatGPT

**Final v1 implementation scope · 22 December 2026** · [Submission blockers](GATES.md) · [Shared scope](README.md) · [Reviewer prompts and acceptance](REVIEW.md)

**User outcome.** Open a real, editable Lab workspace in ChatGPT, land on the requested step and follow the buyer's changes. One clear operation per model tool. Keep the final approval in the panel. The [draft package](../../plugins/chatgpt/plugin.json) uses the skill [lab](../../plugins/chatgpt/skills/lab/SKILL.md). The public OAuth server and full workspace are implementation deliverables. See the [implemented example and account handoff](../LAB_MCP.md#default-example-and-app-handoff).

## Buyer experience

Build the [shared screen contract](README.md#screen-contract) and [project continuity](README.md#project-continuity-across-hosts) into one self-contained panel. Match the Lab web interface using shared components. Show **Ask ChatGPT**, **Resume in ChatGPT** and **Open app ↗** only where applicable. Bundle only this host’s branding. Every account gets the isolated LAB-101 example at first login.

1. For a new request use `identify_lab_product`, `get_lab_form` and `validate_lab_details`. Save partial work with `create_lab_draft`. For follow-ups, read the current selection with `read_lab_screen` and patch the owned revision with `update_lab_draft`.
2. **View vendors** reads saved data only. Start `start_lab_checks` once after an explicit request or **Check prices & contacts** click. Use `list_lab_vendors` and `read_lab_progress` to follow the requested range in batches of up to ten. Use `save_lab_result` only for validated real observations. Follow the [stop and resume rules](README.md#exactly-when-step-2-starts). LAB-101 runs the same check and progress calls against the fixture without saving or looking anything up externally.
3. Apply the [delivery contract](README.md#step-2-to-step-3-acceptance-contract) across all 46 products. Keep approval panel-only. Step 3 uses `list_lab_quotes` and `read_lab_quote`. Returning to Step 2 keeps the original quote and checks only new addresses for submission.
4. Never display subscription prompts, packages, account prices or upgrade buttons. On a Team or upgrade request say “This action can only be activated from the TrialAgents Lab app.” Provide **Open app ↗** in a separate tab. Preserve vendor prices.
5. Reject personal email discovery and promotional outreach, including requests disguised as quotes. Never access another buyer’s data. Use the [five positive and three negative scenarios](REVIEW.md#five-positive-cases) as the submission test set.

Use the [host listing and category prompts](../../plugins/chatgpt/README.md) and [public page targets](README.md#release-identity). Keep the nine categories and all 46 products above the feature walkthrough. The skill is `lab`. The release must pass the [shared acceptance tests](REVIEW.md#release-gates) in this host independently.

## Connection and panel

For Step 3 implement the [quote revision checks](README.md#quote-revision-checks) through app-only `lab_panel_read`. Check only the authorized revision every 10 seconds while visible. Fetch the quote again only after a change. Pause offscreen, recheck on resume and stop on teardown. No direct SSE, WebSocket, external fetch or model invocation. Test with an unchanged quote, a new reply during editing and an account switch.

- Use Streamable HTTP at `https://mcp.trialagents.com/lab/chatgpt`. This exact URL is the OAuth resource. Serve `/.well-known/oauth-protected-resource/lab/chatgpt`, advertise the shared TrialAgents issuer, scope `mcp:tools` and Lab policy links. Use DCR, PKCE, refresh and revocation as in the shared service.
- In `mcp.json`, declare `streamable-http`, OAuth, DCR, base scope, and explicit HTTPS URLs on `intel.trialagents.com` for `/oauth/lab/authorize`, `/oauth/lab/token` and `/oauth/register`. Fill a missing resource only in Lab's dedicated authorize/token wrappers. Reject a mismatched one. Test code exchange and refresh. Web connection management uses `/api/account/chatgpt?product=lab`.
- On `open_lab` only, set `_meta.ui.resourceUri` and `openai/outputTemplate` to the same content-addressed `ui://trialagents-lab/chatgpt-workspace-<digest>.html`. Return `text/html;profile=mcp-app`. Recognize previous valid Lab addresses for this host so reopening a conversation still works. Reject cross-host addresses.
- Use `https://lab.trialagents.com` as the dedicated `ui.domain` and `openai/widgetDomain`. Confirm uniqueness in review. Declare empty connect, resource and frame allowlists in standard and compatibility CSP. Permit only required first-party redirects. Use host confirmation for external source links. No embedded vendor sites or arbitrary redirects.
- Use the standard MCP Apps bridge for tools, context, messages, links and capability-checked downloads. Ask for fullscreen once after first render if supported. Adapt to inline and narrow layouts if denied. ChatGPT supplies the sandbox frame. The panel itself must never load the Lab website in another frame.
- Validate the OAuth subject and audience on every operation. Bind workspace state to `openai/session` when present. Without a reliable session, require a server-issued, short-lived panel context scoped to the buyer. Never use session metadata as authorization.

## Model tools

Flags below give `readOnlyHint / destructiveHint / openWorldHint`. Require explicit booleans. Keep separate tool names, narrow object schemas, titles and safe results. Do not expose a generic executor. Every body that writes uses a stable request ID. Use `idempotentHint: true` only where retries demonstrably have no additional effect.

| Tool | Minimal inputs → visible result | Flags |
| --- | --- | --- |
| `open_lab` | Optional screen and owned reference → workspace, destination, initial summary. Pure render, no job or draft creation. | T/F/F |
| `read_lab_screen` | Panel instance → current step, draft revision, selection and permitted visible fields. | T/F/F |
| `identify_lab_product` | Buyer-supplied product phrase → candidate IDs or ambiguity. | T/F/F |
| `get_lab_form` | Product and optional variant → active requirements and supported choices. | T/F/F |
| `validate_lab_details` | Product, variant, answers and country → missing fields or validated preview, no vendor lookup. | T/F/F |
| `create_lab_draft` | Valid supplied fields → account-owned draft and revision, even if required fields remain. | F/F/F |
| `update_lab_draft` | Draft, base revision, allowed field or selection changes → refreshed draft, invalidate stale review. | F/T/F |
| `start_lab_checks` | Authorized scope, validated draft and revision → bounded job, count and cursor. LAB-101 returns fixture progress only. No external request from this handler. | F/F/F |
| `list_lab_vendors` | Draft and cursor → paged saved listings, evidence, current status and next cursor. | T/F/F |
| `search_lab_catalogue` | Permitted public product terms → bounded internal reference matches. | T/F/F |
| `read_lab_progress` | Job and cursor → checked, outstanding, current item and deltas. No heartbeat write. | T/F/F |
| `save_lab_result` | Job, expected row, permitted observation and source → updated row and progress. Can replace cached matches. | F/T/F |
| `list_lab_quotes` | Optional page → own requests, statuses and reply counts. | T/F/F |
| `read_lab_quote` | Owned request reference → authorized comparable reply fields and unresolved costs. | T/F/F |

The flags assume a closed Lab store. External web research is a separate host capability when available and intended. Never require another plugin to complete a Lab tool. If a handler later performs an open-ended lookup or sends information externally, split it out, disclose it and reassess the flags. Do not copy the existing private endpoint's annotations unchanged.

## App-only controls

Use `_meta.ui.visibility: ["app"]`, `openai/widgetAccessible: true` and `openai/visibility: private` for each panel-only descriptor. Reject model attempts and authenticate server-side even if a flag is ignored. Prefer distinct typed controls over one all-powerful transport.

| Panel tool | Permitted effect | Flags |
| --- | --- | --- |
| `lab_panel_read` | Owned buyer view, approved fields, progress and revision-only reads. No access to raw account, billing, staff or vendor credentials. | T/F/F |
| `lab_panel_state` | Save minimal selection, preferences, an authorized draft revision, or the buyer's archive or restore choice. | F/T/F |
| `lab_panel_review` | Create the time-limited review snapshot. | F/F/F |
| `lab_panel_submit` | Explicit buyer click, reviewed snapshot, one-time confirmation and identity mode. Queue staff review for new contacts only. Reviewer delivery stays in the test mailbox. | F/T/T |
| `lab_panel_cancel` | Confirmed cancellation of remaining eligible unsent work, or stopping a running price check. | F/T/F |
| `lab_panel_followup` | Explicit buyer click on a previewed plain-text message to one approved, already contacted recipient. The server resolves the address and applies the existing limits. Sends directly to the vendor without staff review. Never available for LAB-101. | F/T/T |
| `lab_panel_document` | User-requested, owned quote PDF delivered privately to the view. | T/F/F |

Permit the panel to use appropriate model-visible operations too. Bind the submit authorization to the exact approved snapshot and buyer outside model-visible content. If the host cannot enforce this boundary, hand off the saved review to the signed-in app. Never substitute a chat command for buyer consent.

## Package and listing

- Portable root `plugins/chatgpt/` contains `plugin.json`, `mcp.json`, `README.md`, `skills/lab/SKILL.md` and matching light/dark logo and composer icons in `assets/`. Validate paths and branding from the ZIP. Keep credentials, account IDs, internal notes and private app bindings out.
- Use `extensions.com.openai` for interface, onboarding skill, review and publication. Preserve any assigned directory identity. For private browser testing only, generate a separate app-bound package with `.app.json` instead of the portable server entry and exclude directory cases.
- Display name **TrialAgents Lab**, subtitle **Find lab vendors & get quotes**, publisher **Atlas Consulting** subject to verified account, category **Education & Research**. Use the [shared listing and starter copy](REVIEW.md) with ChatGPT as the sole host. Put five positives and three negatives under review, tool names only in `tools_triggered`. Keep walkthrough URL and reviewer access current.
- Keep the candidate commerce answer **false** only if the portal definition covers this quote-only design without a sale or payment. Disclose supplier pricing, quote requests and controlled external contact explicitly. Confirm classification before submission. No plan promotions, purchasing, payment execution or subscriptions. Do not use the declaration to skip product eligibility checks.
- Validate against [OpenAI's plugin guidelines](https://developers.openai.com/plugins/plugin-guidelines), [submission reference](https://developers.openai.com/plugins/deploy/submission) and [UI reference](https://developers.openai.com/plugins/build/chatgpt-ui). Treat compatibility metadata as a tested implementation choice.
