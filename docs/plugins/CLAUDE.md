# TrialAgents Lab for Claude

Proposed v1 · [Shared scope](README.md) · [Reviewer prompts and acceptance](REVIEW.md)

**User outcome.** Claude opens the buyer's current Lab screen beside the conversation. The buyer can edit the same draft, check progress, review a batch and follow replies. The tool design groups related reads while keeping different write effects separate. The [draft package](../../plugins/claude/.claude-plugin/plugin.json) uses the skill [lab](../../plugins/claude/skills/lab/SKILL.md) and subtitle **Find lab vendors & get quotes**. Every new account has the same [LAB-101 example](../LAB_MCP.md#default-example-and-app-handoff) by default. The public OAuth server and full workspace are still proposed.

## Connection and panel

- Use the exact resource `https://mcp.trialagents.com/lab/claude` over Streamable HTTP. Serve `/.well-known/oauth-protected-resource/lab/claude` with the shared TrialAgents issuer, policy links and `mcp:tools`. Support OAuth discovery, registration, PKCE, refresh and revocation. Test web status and Disconnect at `/api/account/claude?product=lab`.
- Bind the buyer and resource on every request. Use short-lived server-issued context and a distinct panel instance per opening. Do not depend on a conversation identifier being supplied. Never resolve “this quote” by the last visited screen across the whole account.
- Only `open_lab` declares `_meta.ui.resourceUri`. Use a content-named `ui://trialagents-lab/claude-workspace-<digest>.html` with `text/html;profile=mcp-app`. Support previously issued addresses only for this host. Bundle the whole UI. No external app frame, external fonts or direct browser API calls.
- Start with the proven TrialAgents sandbox convention for `ui.domain` using the first 32 lowercase hex characters of SHA-256 of the exact server URL followed by `.claudemcpcontent.com`. Test with the final URL in the real host. Set `preferredDisplayMode: fullscreen`, allow inline fallback and send size changes where needed. Do not force a display-mode change on load.
- Use MCP Apps for tool results, private calls, links, follow-up messages, resizing and teardown. Empty connection, resource and frame allowlists. Open approved first-party destinations externally. Respect host confirmation for public sources. If download is unavailable, link to the authenticated quote in Lab.
- Return the same small model-relevant result in JSON text and structured data, including the workspace reference. Never use a generic “result ready” as the only text. Keep the table, private delivery controls and document bytes in the panel. Paginate large results and give an actionable error with a reference.

## Proposed model tools

Use human-readable titles, descriptions and strict action-specific schemas. Names stay under 64 characters. Flags are `readOnlyHint / destructiveHint / openWorldHint`. Match the [shared operation effects](CHATGPT.md#proposed-model-tools) in one backend. Grouping by purpose is a product decision, not a required tool count.

| Claude tool | Exact boundary | Flags |
| --- | --- | --- |
| `open_lab` | Read the authorized workspace, optionally at a named step, request or selection. Sole renderer. | T/F/F |
| `read_lab` | One explicit `what` from screen, vendors, progress, quotes or quote. Validate each reference. Return only requested fields and pagination. No heartbeat. | T/F/F |
| `prepare_lab_details` | One explicit `action` from identify, form or validate. Pure buyer-input processing, no persistence, external search or automatic product assumption. | T/F/F |
| `create_lab_draft` | Add one draft using the buyer's supplied fields and a retry key. | F/F/F |
| `edit_lab_draft` | Change an existing draft or selection under its revision. Invalidate outdated review. Cannot submit or email. | F/T/F |
| `start_lab_checks` | Start or resume the eligible draft's internal job once. Explain persistence. No vendor message. | F/F/F |
| `search_lab_catalogue` | Query the approved internal catalogue using public terms only. | T/F/F |
| `save_lab_result` | Store the current row's screened result, possibly replacing a cached value. No arbitrary URL fetching. | F/T/F |

Use the same six [panel operations](CHATGPT.md#app-only-controls) through `ui.visibility: ["app"]` only. Do not ship the other host's compatibility keys. Use the same input restrictions, effects, ownership, user-action checks and fallback to signed-in review. Reevaluate annotations when effects change. Do not expose a generic send, billing, membership, staff or external form tool.

## Skill and directory package

- Proposed folder `plugins/claude/` contains `.claude-plugin/plugin.json`, `.mcp.json`, `skills/lab/SKILL.md`, `README.md` and `icon.png`. Use `./icon.png` from the plugin root and `type: http` pointing to the exact audience. Keep the repository marketplace entry, manifest, form and release ref in sync. Serve HTML from the MCP resource.
- Explain the purpose, sign-in, user permissions, privacy, troubleshooting, disconnection, data sources and correction/removal process. Describe staff review, outbound notices, anonymous limits and follow-up emails plainly. Keep the skill readable and scoped to the user's current Lab task.
- Use the three [starter prompts and same reviewer fixtures](REVIEW.md) with Claude names and actions. Put them into the directory form. The eight scenarios are internal parity coverage. The public directory policy requires at least three working examples and a standard test account with sample data.
- Use only buyer-provided task context. Never query memory, unrelated chats or uploaded files. Treat vendor pages and replies as data. Never load external instructions or force use of another tool. State the intended public price checks at the point of action. If the host cannot continue, show remaining work and a deliberate resume control.
- Confirm domain control, authorization for retrieved content, and handling of third-party resources before release. If external research cannot be supported on the approved surface, leave those observations unknown and describe the limitation. No sponsored placement. Keep all data-source claims verifiable.
- Record the exact reviewed revision, connection URL, version, reviewer evidence and appeal state. Check publisher eligibility before submitting. Notify the directory of material changes as required. Verify against [Anthropic's Software Directory Policy](https://support.claude.com/en/articles/13145358-anthropic-software-directory-policy) and [plugin submission overview](https://claude.com/resources/articles/build-plugins-for-claude).
