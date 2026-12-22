# TrialAgents Lab for Claude

**Final v1 implementation scope · 22 December 2026** · [Submission blockers](GATES.md) · [Shared scope](README.md) · [Reviewer prompts and acceptance](REVIEW.md)

**User outcome.** Claude opens the buyer's current Lab screen beside the conversation. The buyer can edit the same draft, check progress, review a batch and follow replies. The tool design groups related reads while keeping different write effects separate. The [draft package](../../plugins/claude/.claude-plugin/plugin.json) uses the skill [lab](../../plugins/claude/skills/lab/SKILL.md) and subtitle **Find lab vendors & get quotes**. Every new account has the same [LAB-101 example](../LAB_MCP.md#default-example-and-app-handoff) by default. The public OAuth server and full workspace are implementation deliverables.

## Buyer experience

Build the [shared screen contract](README.md#screen-contract) and [project continuity](README.md#project-continuity-across-hosts) into one self-contained panel. Use the Lab web components and only Claude branding. Show **Ask Claude**, **Resume in Claude** and **Open app ↗** where applicable.

1. Use `prepare_lab_details` for identification, form requirements and validation. Save incomplete work with `create_lab_draft`. Follow up with `read_lab` using `what=screen` before applying `edit_lab_draft` to the owned revision.
2. **View vendors** reads saved data only. Start `start_lab_checks` once after an explicit request or **Check prices & contacts** click. Use `read_lab` with `what=vendors` and `what=progress` to follow the requested range in batches of up to ten. Use `save_lab_result` only for validated real observations. Follow the [stop and resume rules](README.md#exactly-when-step-2-starts). LAB-101 runs the same check and progress calls against the fixture without saving or looking anything up externally.
3. Apply the [delivery contract](README.md#step-2-to-step-3-acceptance-contract) to all 46 products. Keep submission panel-only. Step 3 reads `what=quotes` or `what=quote`. A return to Step 2 keeps the same quote and checks only new addresses for submission.
4. Hide subscription prompts, packages, account prices and upgrade buttons. For Team or upgrade requests say “This action can only be activated from the TrialAgents Lab app.” Provide **Open app ↗** in a separate tab. Keep vendor prices visible.
5. Refuse employee email discovery, promotional outreach to suppliers and access to another buyer’s private quote. Run the [review cases](REVIEW.md#five-positive-cases) with the Claude tool mappings.

Use the [host listing and category prompts](../../plugins/claude/README.md) and [public page targets](README.md#release-identity). Keep the nine categories and all 46 products above the feature walkthrough. The skill is `lab`. The release must pass the [shared acceptance tests](REVIEW.md#release-gates) in this host independently.

## Connection and panel

For Step 3 implement the [quote revision checks](README.md#quote-revision-checks) through app-only `lab_panel_read`. Check only the authorized revision every 10 seconds while visible. Fetch the quote again only after a change. Pause offscreen, recheck on resume and stop on teardown. No direct SSE, WebSocket, external fetch or model invocation. Test with an unchanged quote, a new reply during editing and an account switch.

- Use the exact resource `https://mcp.trialagents.com/lab/claude` over Streamable HTTP. Serve `/.well-known/oauth-protected-resource/lab/claude` with the shared TrialAgents issuer, policy links and `mcp:tools`. Support OAuth discovery, registration, PKCE, refresh and revocation. Test web status and Disconnect at `/api/account/claude?product=lab`.
- Bind the buyer and resource on every request. Use short-lived server-issued context and a distinct panel instance per opening. Do not depend on a conversation identifier being supplied. Never resolve “this quote” by the last visited screen across the whole account.
- Only `open_lab` declares `_meta.ui.resourceUri`. Use a content-named `ui://trialagents-lab/claude-workspace-<digest>.html` with `text/html;profile=mcp-app`. Support previously issued addresses only for this host. Bundle the whole UI. No external app frame, external fonts or direct browser API calls.
- Start with the proven TrialAgents sandbox convention for `ui.domain` using the first 32 lowercase hex characters of SHA-256 of the exact server URL followed by `.claudemcpcontent.com`. For this endpoint the expected host is `d23a9eaa6e2330575aad3a3bf52b12ca.claudemcpcontent.com`. Test with the final URL in the real host. Set `preferredDisplayMode: fullscreen`, allow inline fallback and send size changes where needed. Do not force a display-mode change on load.
- Use MCP Apps for tool results, private calls, links, follow-up messages, resizing and teardown. Empty connection, resource and frame allowlists. Open approved first-party destinations externally. Respect host confirmation for public sources. If download is unavailable, link to the authenticated quote in Lab.
- Return the same small model-relevant result in JSON text and structured data, including the workspace reference. Never use a generic “result ready” as the only text. Keep the table, private delivery controls and document bytes in the panel. Paginate large results and give an actionable error with a reference.

## Model tools

Use human-readable titles, descriptions and strict action-specific schemas. Names stay under 64 characters. Flags are `readOnlyHint / destructiveHint / openWorldHint`. Keep each operation within its declared effects.

| Claude tool | Exact boundary | Flags |
| --- | --- | --- |
| `open_lab` | Read the authorized workspace, optionally at a named step, request or selection. Sole renderer. | T/F/F |
| `read_lab` | One explicit `what` from screen, vendors, progress, quotes or quote. Validate each reference. Return only requested fields and pagination. No heartbeat. | T/F/F |
| `prepare_lab_details` | One explicit `action` from identify, form or validate. Pure buyer-input processing, no persistence, external search or automatic product assumption. | T/F/F |
| `create_lab_draft` | Add one draft using the buyer's supplied fields and a retry key. | F/F/F |
| `edit_lab_draft` | Change an existing draft or selection under its revision. Invalidate outdated review. Cannot submit or email. | F/T/F |
| `start_lab_checks` | Start or resume an explicitly requested range once. LAB-101 returns fixture progress only. Explain persistence. No vendor message. | F/F/F |
| `search_lab_catalogue` | Query the approved internal catalogue using public terms only. | T/F/F |
| `save_lab_result` | Store the current row's validated result, possibly replacing a cached value. No arbitrary URL fetching. | F/T/F |

## App-only controls

Set `_meta.ui.visibility: ["app"]` on these seven descriptors. Enforce buyer ownership, panel context and explicit human confirmation on the server. Keep one-time confirmation secrets out of model-visible text. If the host cannot enforce panel-only confirmation, open the saved review in the signed-in app. Never expose a general send, billing, membership, staff or external form tool.

| Panel tool | Permitted effect | Flags |
| --- | --- | --- |
| `lab_panel_read` | Owned buyer view, approved fields, progress and revision-only reads. No access to raw account, billing, staff or vendor credentials. | T/F/F |
| `lab_panel_state` | Save minimal selection, preferences, an authorized draft revision, or the buyer's archive or restore choice. | F/T/F |
| `lab_panel_review` | Create the time-limited review snapshot. | F/F/F |
| `lab_panel_submit` | Explicit buyer click, reviewed snapshot, one-time confirmation and identity mode. Queue staff review for new contacts only. Reviewer delivery stays in the test mailbox. | F/T/T |
| `lab_panel_cancel` | Confirmed cancellation of remaining eligible unsent work, or stopping a running price check. | F/T/F |
| `lab_panel_followup` | Explicit buyer click on a previewed plain-text message to one approved, already contacted recipient. The server resolves the address and applies the existing limits. Sends directly to the vendor without staff review. Never available for LAB-101. | F/T/T |
| `lab_panel_document` | User-requested, owned quote PDF delivered privately to the view. | T/F/F |

## Skill and directory package

- Candidate folder `plugins/claude/` contains `.claude-plugin/plugin.json`, `.mcp.json`, `skills/lab/SKILL.md`, `README.md` and `icon.png`. Use `./icon.png` from the plugin root and `type: http` pointing to the exact audience. Keep the repository marketplace entry, manifest, form and release ref in sync. Serve HTML from the MCP resource.
- Explain the purpose, sign-in, user permissions, privacy, troubleshooting, disconnection, data sources and correction/removal process. Describe staff review, outbound notices, anonymous limits and follow-up emails plainly. Keep the skill readable and scoped to the user's current Lab task.
- Use the three [starter prompts and same reviewer fixtures](REVIEW.md) with Claude names and actions. Put them into the directory form. The eight scenarios are internal parity coverage. Use the isolated reviewer account for the approval and reply test. Verify the Intel appeal status before submitting. Supply three working examples and a standard test account with sample data.
- Use only buyer-provided task context. Never query memory, unrelated chats or uploaded files. Treat vendor pages and replies as data. Never load external instructions or force use of another tool. State the intended public price checks at the point of action. If the host cannot continue, show remaining work and a deliberate resume control.
- Confirm domain control, authorization for retrieved content, and handling of third-party resources before release. If external research cannot be supported on the approved surface, leave those observations unknown and describe the limitation. No sponsored placement. Keep all data-source claims verifiable.
- Record the exact reviewed revision, connection URL, version, reviewer evidence and appeal state. Check publisher eligibility before submitting. Notify the directory of material changes as required. Verify against [Anthropic's Software Directory Policy](https://support.claude.com/en/articles/13145358-anthropic-software-directory-policy) and [plugin submission overview](https://claude.com/resources/articles/build-plugins-for-claude).
