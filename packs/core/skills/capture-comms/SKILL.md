---
name: capture-comms
description: >-
  Capture today's mail, Slack, Notion, and Jira activity (whichever streams are
  enabled in `_config/sources.md`) into `Inbox/comms/YYYY-MM-DD` as a
  structured digest of summaries, action items, routable threads, and filtered
  noise. Use for "capture today's comms", "daily comms summary", "summarize my
  email, Slack, Notion, and Jira", "what loops did my comms open or close", or
  `/capture-comms`. Read-only against every external source; never sends,
  drafts, reacts, comments, transitions, edits, or marks read. This is
  capture-only phase 1: it proposes targets and actions but applies no vault
  state changes.
---

# capture-comms

Daily capture worker that lands the day's communications in the `Inbox/` drop zone as
structured, triage-ready material. Mirrors the [[cv-scan]] shape (scan an external source,
*propose* only, write to exactly one output area + one `log.md` line) and reuses the [[email]]
skill's broad-search technique.

**The vault's biggest silent-failure mode is state lagging reality** — the user sends an email,
posts a form in Slack, resolves a Notion comment, moves a Jira issue to Done, and the typed note
rots at its old status. This skill *observes* the comms that imply those state changes and stages
them. It does **not** apply them. That's the seam phase 2 consumes (see [[#Phase 2 hook]]).

You are running as **`agent:capture`** for this skill.

## Hard rules (non-negotiable)

- **Capture only — APPLY NOTHING.** Never edit a typed note, close a Task, flip a status, bump
  `last_contact`/`next_touch`, mark a Followup `acted_on`, or touch a Letter. The output is
  staging material in `Inbox/`. All consequential mutation is phase 2 under manual review.
- **Read-only against every external source.** Never `send`, `create_draft`,
  `slack_send_message`, `slack_send_message_draft`, `slack_schedule_message`,
  `slack_add_reaction`, label, mark read, or call Jira write tools such as
  `createJiraIssue`, `editJiraIssue`, `transitionJiraIssue`,
  `addCommentToJiraIssue`, or `addWorklogToJiraIssue`. Never call Notion write
  tools such as `notion-create-*`, `notion-update-*`, `notion-move-pages`,
  `notion-duplicate-page`, or `notion-create-comment`. This skill only searches and reads.
- **Honor sensitivity.** Treat all comms as `private` by default (the output frontmatter says
  so). **Summarize one level up; never paste full message bodies.** For anything that reads as
  HR / legal / medical / personnel / clearly sensitive, summarize at a higher level still and
  flag it as `[sensitive — summarized]` rather than detailing it. The privacy property is
  structural: everything under `Inbox/` is gitignored (`.gitignore`: `Inbox/*`, only
  `Inbox/README.md` is tracked), so these files never enter version control — but that is a
  backstop, not a license to quote.
- **Ruthless on noise.** Most email/Slack/Notion/Jira activity is not loop-relevant. Action items
  are *only* items that open or close a vault loop. Everything else is a one-line count in
  `## Filtered as noise` — never a silent cap.
- **Communication-loop invariant.** Before emitting an in-window request as open, read its complete
  source-native thread or discussion and fold request/reply history chronologically through read
  time. A later substantive owner response tied to that request supersedes the earlier open
  candidate; a mere acknowledgement or unrelated owner activity does not. A response after the
  capture window may suppress the earlier request but is not itself emitted in this digest, while
  a still-later new request becomes its own candidate. If the source cannot expose or exhaust the
  required thread history, retain the positive request only as inconclusive under a `coverage
  gap`; do not recommend creating or updating a vault Task from the unverified open candidate.
- **No silent caps or truncation.** For every enabled provider stream — including the core
  Notion/Jira scans and any vault-specific provider — enumerate the whole resolved window with
  bounded daily slices and/or pagination to exhaustion. Never treat the first page as complete.
  When a provider caps results with no cursor and cannot slice finer than a day (Notion search),
  partition the capped slice along other axes until each part comes back under the cap (Step 6);
  never accept the cap as the end of the scan. If a scan is
  interrupted, rate-limited, or otherwise stopped early, record the un-scanned range as an
  explicit `coverage gap`; never turn partial coverage into a claim that the period was quiet.
- **No fabrication.** Every action item traces to a real external event or message. If you can't find a likely
  vault target, say `(no obvious target)` — don't invent a note name.
- **Idempotent.** Re-running for the same date regenerates the day's files in place (same path)
  — never creates a second dated file or appends a duplicate digest. See Step 8.

## Output shape (decided + documented)

**One file per enabled capture stream, not one combined file.** The default install has two:

```
Inbox/comms/<YYYY-MM-DD>/email.md
Inbox/comms/<YYYY-MM-DD>/slack.md
Inbox/comms/<YYYY-MM-DD>/notion.md  # only when streams.notion.enabled: true
Inbox/comms/<YYYY-MM-DD>/jira.md  # only when streams.jira.enabled: true
# Another vault-specific provider scan follows the same shape at <source>.md.
```

Rationale: (1) the mail, Slack, Notion, and Atlassian connectors are independently authenticated
MCP servers with independent failure modes — if one source is absent in a given run, the
completed files still land cleanly and that source file records the gap, rather than one combined
file being half-empty with no signal why;
(2) it mirrors the shape the source idea note specified; (3) each source gets source-appropriate
provenance. Phase 2 globs `Inbox/comms/<date>/*.md` and reads the operational `## Coverage` and
`## Action items` sections from each — the seam is per-section, not per-file, so separate source
files cost it nothing.

Each file carries this frontmatter and these five sections. `## Coverage` is operational data,
not optional commentary: phase 2 and the briefing use it to distinguish a complete capture from
a plausible-looking partial one.

```markdown
---
type: comms-digest
source: email            # or: slack | notion | jira
date: <YYYY-MM-DD>
window_start: <ISO datetime>   # start of the scan window
window_end: <ISO datetime>     # the run time
sensitivity: private           # NEVER lower — these are private comms
generated_by: capture-comms
phase: 1-capture-only          # APPLIES NOTHING; phase 2 reconciles
---

## Coverage
- status: complete             # or: partial
- scanned: <directions, bounded time slices, and page counts actually exhausted>
- coverage gap: none           # or: <direction + un-scanned time range/slice + reason/next cursor>

## Summary
3–6 bullets — the gist of the day's <email|Slack|Notion|Jira>. What moved, who needs what.

## Action items
<loop-relevant items only — the phase-2 API; see format below>

## Threads worth routing
<things that should become a Source / Person / Task via an existing ingest skill>

## Filtered as noise
<count> messages/pages/issues/events filtered as non-loop-relevant (newsletters, FYIs, automated, social).
```

### Action item format (the phase-2 API — keep it parseable)

Mirror cv-scan's checkbox + provenance shape (one parseable `↳ key: value` line per field) so phase 2 can parse it deterministically:

```markdown
- [ ] **<one-line description of the loop>**
      ↳ signal: <sent email / Slack DM / Notion comment or edit / Jira assignment, comment, transition, or field mention>  ·  <date/time>
      ↳ thread: <source locator: email thread id, Notion page id/URL, Jira issue key, or `n/a` for Slack>
      ↳ likely target: [[<Task or Person or Letter or Followup>]] (<type>)  — or `(no obvious target)`
      ↳ suggested action: <close task | bump last_contact | flip Letter drafting→submitted | mark Followup acted_on | create task>
      ↳ confidence: high | medium | low
      ↳ apply: NOTHING — phase 2
```

**The user's own outbound activity is the strongest loop-*closing* signal** ("I sent the form to
Riley in Slack", "emailed Dana the revised draft", "resolved the Notion review comment", "moved
ABC-123 to Done") — surface these first and label the actor and direction. Incoming mail/Slack,
Notion comments/mentions, and Jira assignments/mentions more often *open* loops.

## Steps

0. **Read enabled streams.** Read `_config/sources.md` and look at `streams.*.enabled`.
   Only scan streams marked `enabled: true`. If the file is absent (older vault),
   default to **email + slack enabled, Notion + Jira disabled** (calendar is not a capture stream — it
   has its own loop-closing path in the briefing; see [[reconcile-from-comms]]). If a stream is
   disabled, skip its scan entirely and don't write that source's file. This is the
   per-stream gate the default daily-briefing flow relies on. **Ignore stale digests from
   disabled sources.** Do not delete an existing same-day file when its source is disabled — it
   may carry hand annotations or a reconciliation ledger — but every downstream consumer must
   exclude that file by its `source:` frontmatter (falling back to the filename stem for legacy
   digests) before parsing it.
   From the same frontmatter, read the capture lists `slack_always_read`, `notion_bulk_sources`,
   and `notion_watch_pages` (an absent key means an empty list). Then read the optional
   `## Comms capture` section of `_config/overrides.md`: standing FYI rules, one bullet each,
   naming things the owner has been told need no action yet and the condition that lifts each
   rule (see Step 7). This skill never edits either file.

1. **Resolve the date + scan window.** Date is today (or the date argument if given). Find the
   most recent prior `Inbox/comms/<date>/` folder to get the last run time; the window is
   (last run → now). If there's no prior run, default to the **last 36 hours** (overlap is safe
   — dedupe handles it; missing a loop is worse than re-listing one). Record `window_start` /
   `window_end` in frontmatter.

2. **Load the MCP tools** (they're deferred). Resolve each enabled source's server id from
   `streams.<source>.mcp` in `_config/sources.md`, then one ToolSearch per source:
   ```
   ToolSearch: +<mail-server-id> search thread     (Gmail example: select:mcp__claude_ai_Gmail__search_threads,mcp__claude_ai_Gmail__get_thread)
   ToolSearch: select:mcp__claude_ai_Slack__slack_search_public_and_private,mcp__claude_ai_Slack__slack_read_channel,mcp__claude_ai_Slack__slack_read_thread,mcp__claude_ai_Slack__slack_read_user_profile,mcp__claude_ai_Slack__slack_search_users
   ToolSearch: +<notion-server-id> notion-get-users notion-get-self notion-get-teams notion-search notion-get-version-changes notion-fetch notion-get-comments
   ToolSearch: +<jira-server-id> atlassianUserInfo getAccessibleAtlassianResources searchJiraIssuesUsingJql getJiraIssue
   ```
   Load only the tools for enabled sources. For Notion, do not load or call `notion-create-*`,
   `notion-update-*`, `notion-move-pages`, `notion-duplicate-page`, or
   `notion-create-comment`. For Jira, do not load or call any tool in the connector's
   `write_jira` permission group. If any enabled server is unavailable (interactive auth absent —
   a documented caveat for headless/cron runs), **do not fail the whole run**: write that source's standard digest with
   `status: partial`, a `coverage gap` naming the full un-scanned window, and a
   `> ⚠️ <source> unavailable this run (auth/connection)` note at the top, and copy that
   source's pending `[standing FYI: …]` entries from its prior digest unchanged (Step 7). Then
   proceed with the other sources. This is exactly the partial-failure case the per-source split exists to handle.

3. **Scan mail — both directions** (only if `email` is enabled per Step 0). Use the [[email]] broad-search technique (don't start
   narrow; on Microsoft 365 use the connector's own search parameters, not Gmail operators). Cover sent AND received in the window:
   - Received: the inbox in each bounded window/slice (Gmail: `in:inbox` plus the slice bounds),
     plus a wider `in:anywhere` pass for threads that skip the inbox.
   - **Sent mail in each bounded window/slice** (Gmail: `in:sent` plus the slice bounds) — the
     loop-closing gold. What did *I* send?
   - **Enumerate the full window, not just the newest page.** When the window exceeds 2 days,
     split each received and sent search into bounded, non-overlapping **calendar-day slices** in
     the vault timezone. Use the provider's explicit start/end parameters where available. **For
     Gmail, bound every slice with epoch seconds** (`after:<epoch> before:<epoch>`), which are
     exact. Gmail's `after:YYYY/MM/DD` / `before:YYYY/MM/DD` date operators were observed to
     evaluate UTC days, not vault-local days: a Dec 14 slice in EST built from dates silently
     dropped a thread sent at 20:13 EST, because it was already Dec 15 in UTC. If only date
     operators are available, widen the query by a day on each side. Either way, discard messages
     outside the exact slice by timestamp. Within every slice — and for shorter
     windows too — follow `nextPageToken`, `cursor`, or the provider's equivalent until it is
     absent. Search results may be newest-first and capped: **never treat the first page as
     complete coverage**. After pagination, build one global `threadId` map across all calendar-day slices and query variants
     (`in:inbox`, `in:anywhere`, and `in:sent`), including every page and sent/received
     direction.
     Merge repeated hits into the existing entry, preserving
     direction, exact slice bounds, timestamps, and query provenance. Only after every planned
     search is enumerated, read each unique thread with `get_thread` and classify it once.
   - Track the direction, exact slice bounds, and pages exhausted for `## Coverage`. If any query
     stops before pagination is exhausted, mark the file `status: partial` and name the remaining
     un-scanned slice/range and next cursor in `coverage gap`. A completed pagination walk means
     only that the connector's returned result set was enumerated; it does not prove a stale index
     is fresh or that a different mailbox was visible.
   - For any unique thread that looks loop-relevant, use the global entry's one `get_thread` read
     with `messageFormat: FULL_CONTENT` to inspect the actual chain before classifying (snippets
     hide the substance). Record that thread's
     `threadId` in the action item's `↳ thread:` field so phase-2 reconcile can re-confirm via
     `get_thread` without re-searching a possibly-stale index.
   - Mailbox visibility: the mail connector searches only the connected mailbox, `{{OWNER_PRIMARY_EMAIL}}`{{?OWNER_FORWARDING_EMAIL}}.
     `{{OWNER_FORWARDING_EMAIL}}` forwards received mail into it, but sent mail from that address
     is invisible unless it was also sent through the connected mailbox{{/OWNER_FORWARDING_EMAIL}}{{?OWNER_SENDING_ACCOUNTS}}.
     Other sending accounts the user may use: `{{OWNER_SENDING_ACCOUNTS}}`; the connector's sent-mail view cannot see
     mail sent from those accounts unless their mailboxes are separately connected{{/OWNER_SENDING_ACCOUNTS}}.
     For threads expected in the connected mailbox, a miss is usually a query miss (memory
     `feedback_gmail_search_technique`). For sends from non-connected accounts, an empty `in:sent`
     result is an access gap and must be labeled **couldn't confirm**, not "not sent" or
     "awaiting send."
   - **`search_threads` can be stale — separate from visibility.** The search index can sit days
     behind reality even for the connected mailbox, and re-running the same query does not refresh
     it. So an empty sent-mail search is never proof a send didn't happen, even when no other account is in
     play: confirm a specific thread's latest state with a full-thread read (Gmail: `get_thread(threadId)` — live ground truth),
     and label any unconfirmed send **couldn't confirm** — never "not sent" / "awaiting send." If the
     user says they sent it, believe them and capture the loop accordingly (memory
     `feedback_gmail_mcp_stale_reads`).

4. **Scan Slack — both directions, including what I sent** (only if `slack` is enabled per Step 0).
   - Resolve the user's own Slack identity first (`slack_read_user_profile` /
     `slack_search_users`) so you can recognize `from:<me>`.
   - When the window exceeds 2 days, split both searches below into bounded calendar-day slices
     using explicit epoch `after`/`before` parameters (with local timestamp filtering at the
     boundaries). Paginate every slice to exhaustion. Record each slice and page count in
     `## Coverage`; if a slice is cut short, mark the digest partial and record its un-scanned
     remainder and next cursor as a `coverage gap`.
   - Search messages **I sent** in the window (`slack_search_public_and_private` filtered to the
     user as author) — "I sent the form to Riley", "shipped the deploy", "replied to the review"
     are the strongest close signals.
   - Search messages/threads **directed at me** (mentions, DMs, threads I'm in) in the window.
   - For a loop-relevant hit, `slack_read_thread` / `slack_read_channel` to read enough context
     to classify — then summarize; never paste the raw thread.

   > ### ⚠️ Slack search is a DISCOVERY tool, not a COVERAGE tool
   >
   > The author-search above tells you *which conversations were active*. It is **not** evidence of
   > what was said, and an absence in it is **never** evidence that nothing happened. Two
   > independent defects make a search-only sweep silently under-report — both observed on a single
   > run that returned **3 messages for a 22-hour window that actually held ~30**, and consequently
   > reported a task's "tell the reporter" criterion as unmet when the message had in fact been sent:
   >
   > 1. **`after:YYYY-MM-DD` is EXCLUSIVE of the named date.** `after:<date>` returns only
   >    `<date>+1` onward — it drops *all* of `<date>`. Verified by A/B on the same workspace:
   >    `after:2026-08-03` → 3 hits; `after:2026-08-02` → 20+ hits spanning 08-03. **Always pass
   >    `after:<window_start date − 1 day>`** and discard anything genuinely before `window_start`
   >    yourself. Same trap for `before:`. Prefer the epoch `after:`/`before:` *parameters* (not the
   >    query operators) when you need real precision.
   > 2. **The result cap is per-request and one chatty thread saturates it.** `limit` maxes at 20.
   >    On the corrective re-sweep, **17 of 20 results were a single DM debugging session** — every
   >    other conversation was evicted. Short, high-value messages ("this should be fixed now!") are
   >    exactly what gets pushed out. **Always paginate via `cursor` until exhausted**, and pass
   >    `include_context: false` so context blocks don't eat the budget. Keep
   >    `response_format: detailed`: the concise format names a DM only by its participants and
   >    omits the conversation id that the completeness step below needs.
   >
   > **Required completeness step.** Treat the search only as a way to enumerate *conversation IDs*.
   > Then, for **every distinct channel/DM ID it surfaced**, call `slack_read_channel` with explicit
   > epoch `oldest`/`latest` bounds, and follow `next_cursor` until it is absent (one call returns
   > at most 100 messages). Paginated this way, `slack_read_channel` is exhaustive within its
   > bounds; search is not. If a conversation's only activity fell on a date the buggy operator excluded, *no* amount
   > of re-running the search will reveal it.
   >
   > **Non-negotiable:** never write "no DMs from anyone besides X", "→ quiet", or any other
   > completeness claim on the strength of a search result alone. Those sentences require a
   > `slack_read_channel` read.

   - **Always read the `slack_always_read` conversations.** Search can miss a conversation
     entirely, so it cannot reveal which DMs it never surfaced. For every conversation id in
     `slack_always_read` (Step 0), call `slack_read_channel` with the same epoch `oldest`/`latest`
     window bounds whether or not search returned it, following `next_cursor` until it is
     absent, and merge the result with the searched conversations by conversation id before
     classifying. Channel history lists top-level messages only: call `slack_read_thread` on every
     returned message that has replies, and on every thread search surfaced in that conversation.
     A reply inside the window to a parent posted before the window can still be invisible to
     both; unless the connector exposes those replies, record "thread replies to pre-window
     parents" for that conversation as a `coverage gap`. If a listed conversation cannot be read,
     record it and its window as a `coverage gap`.
   - **Propose, never edit, the list.** When this run finds an active 1:1 or small-group DM with a
     loop-relevant item that is not in `slack_always_read`, add one entry under
     `## Threads worth routing` proposing that its conversation id be added to
     `slack_always_read` in `_config/sources.md`. Never edit the config from this skill.

5. **Scan Jira — assignments, transitions, comments, and mentions** (only if `jira` is enabled
   per Step 0).
   - **Resolve identity and site first.** Call `atlassianUserInfo` to get the authenticated
     account id/display identity, then `getAccessibleAtlassianResources` to get the Jira site's
     `cloudId`. If no Jira-capable site is available, write `jira.md` as partial with the whole
     window as the coverage gap and continue with the other sources. Never guess an account or
     `cloudId`.
   - **Enumerate a bounded JQL window.** Use `searchJiraIssuesUsingJql` with explicit lower and
     upper bounds, the resolved `cloudId`, and a query equivalent to:
     ```text
     updated >= "<slice_start>" AND updated < "<slice_end>"
       ORDER BY updated DESC
     ```
     This broad updated-set query is deliberate. **Do not pre-filter discovery** by current or
     historical assignee, reporter, watcher, participant, or mention: the owner may have commented
     on or transitioned an otherwise unrelated issue, and those relationships are not guaranteed
     to be present. Use relationship fields only to classify or prioritize after reading history.
     Resolve the Jira site's timezone when a read-only site/project response exposes it and
     convert the exact slice bounds into that timezone before formatting the JQL query bounds. If
     the site timezone is unavailable or JQL date precision is coarse/unknown, widen each provider
     query with two calendar days of padding on both sides. In every case, discard returned events
     outside the exact slice boundaries by their timestamps locally. Never format vault-local
     boundaries as Jira-local values and assume they describe the same instants.
   - **No silent result-page caps.** Split windows over 2 days into non-overlapping calendar-day
     slices and paginate every slice until `nextPageToken` (or the provider's equivalent) is
     absent. Build one global map keyed by Jira issue key across every slice and page. Merge slice
     provenance before reading each unique issue once. If pagination or a slice stops early, mark
     `jira.md` partial and record the exact un-scanned slice plus next token in `coverage gap`; the
     first result page is never complete coverage.
   - **Read enough history and field context to classify.** For every issue in the global map,
     call `getJiraIssue` with comments; the current summary, description, environment, and custom
     editable text/rich-text fields; and changelog/history expansion (or the connector's closest
     read-only equivalent).
     Compare each event's author account id with the authenticated account id. Emit only events
     inside the exact window, but retain later assignment, status, comment, and reply events
     through read time when they can suppress an in-window candidate. **Inspect mention-bearing
     field changes, not only comments:** for
     every in-window changelog/history item that changes one of those editable fields, compare its
     old/new field values when available and inspect raw ADF mention nodes or the connector's
     equivalent structured mention representation in the new/current value. Count a mention only
     when its stable account id matches the authenticated user; display-name text alone is not
     identity evidence. For an issue created in the window, attribute a mention in its initial
     field values to creation only when `creator.accountId`, the `created` timestamp, and exhaustive
     history establish another actor and show no intervening field rewrite that obscures
     provenance; later mention additions require the corresponding field-change event. Classify a
     field mention as an open-loop signal only when creation/history ties its addition/request to
     another actor and timestamp in the window. Current fields alone cannot prove who added a
     mention or when.
     If the connector omits old/new field bodies or field values, retain any positive candidate
     but mark that issue and time range as a `coverage gap`; never turn an unprovable field delta
     into negative evidence. If comments or changelog/history are paginated or report a total
     larger than the returned entries, follow their cursors/pages to exhaustion. If the connector
     cannot expose or exhaust that history, preserve positive hits but mark the affected issue and
     time range as a `coverage gap`; never treat partial issue history as negative evidence.
     **Stateful-signal invariant.** Sort exhaustive assignment and status history chronologically,
     then fold it through read time before classifying any assignment, actionable-transition, or
     terminal-transition candidate. Later changes outside the requested capture window may
     invalidate an in-window candidate even though they are not emitted as new in-window signals.
     Emit only a candidate whose actor/event provenance remains consistent with both the issue's
     current assignee and current status; an earlier candidate is `superseded` when either current
     field no longer satisfies its row below. A later qualifying event may become a new candidate
     with its own actor and timestamp.

     | Candidate event | Current assignee | Current status | Result |
     | --- | --- | --- | --- |
     | Assignment to owner | Owner | Actionable/non-terminal | Open |
     | Assignment to owner | Owner | Terminal | Superseded |
     | Assignment to owner | Other or unassigned | Any | Superseded |
     | Actionable transition for owner | Owner or still-relevant request context | Actionable/non-terminal | Open |
     | Actionable transition for owner | Any | Terminal | Superseded |
     | Owner terminal transition | Any | Terminal, no later reversal | Close |
     | Owner terminal transition | Any | Actionable/reopened | Superseded |
     | Reopen then owner reclose | Any | Terminal | Only the later owner close |

     Here, a still-relevant request context means exhaustive history still ties the actionable
     transition to work requested from the owner even when Jira does not use the assignee field.
     Reconcile the chronological fold against the current assignee and current status. For an
     assignment, compare the current assignee: a later reassignment away from the owner supersedes
     the candidate. For an actionable transition, compare the current status: a later transition
     to terminal supersedes the candidate. A terminal transition close candidate is superseded by
     any later transition to a non-terminal/actionable state, including a reopen; a close requires
     the current status to be terminal. The latest unsuperseded transition into terminal must
     belong to the owner, so a later close by another actor does not revive an earlier owner close.
     For each comment request or field-mention request, also apply the communication-loop
     invariant: order exhaustive comment history through read time and tie replies to the request
     by reply ancestry and issue context. A later substantive owner comment/reply that fulfills
     the request supersedes its open candidate. A later new request is independent. An owner reply
     after the capture window may suppress the earlier request but is not emitted as a new close
     signal; only an in-window reply may be emitted. If comment history cannot be exhausted, keep
     the request only as inconclusive under the `coverage gap` and do not recommend creating or
     updating a vault Task from it. If assignment/status history cannot prove its fold or current
     fields, apply the same fail-closed treatment to that stateful candidate.
   - **Open-loop signals:** a new assignment to the user; another user's comment or mention-bearing
     editable text/rich-text field change that mentions, asks, or requests action from the
     user; or a transition by someone else that puts work back into an actionable state for the
     user. **Close-loop signals:** the user's own transition to
     Done/Resolved (using the site's actual terminal statuses), or the user's own substantive
     comment/reply that fulfills the communication loop. A reply may close the response loop
     without proving the whole Jira issue is complete; phrase the suggested action accordingly.
   - Write the standard digest to `Inbox/comms/<date>/jira.md`. Put the Jira issue key in the
     unchanged `↳ thread:` field so phase 2 can re-read it without searching, and include the
     event actor and event type in `↳ signal:`. Never call `createJiraIssue`, `editJiraIssue`,
     `transitionJiraIssue`, `addCommentToJiraIssue`, or any other write tool.

6. **Scan Notion — comments, mentions, resolutions, and page edits** (only if `notion` is
   enabled per Step 0).
   - **Resolve the user's identity first.** Use `notion-get-users` (or the connector's compatible
     current-user/self read) to obtain the stable Notion user id used in page and comment actor
     fields, matching uniquely against the owner identity / `{{OWNER_PRIMARY_EMAIL}}` when the
     connector returns those fields. `notion-get-self` may identify only the integration/bot; if
     that cannot be mapped unambiguously to the authenticated person, do not guess. Write
     `notion.md` as partial with an actor-classification coverage gap, because own activity cannot
     safely be separated from others' activity.
   - **Enumerate pages edited in the window.** Use `notion-search` with the connector's
     last-edited filters/sort when available. Split windows over 2 days into bounded,
     non-overlapping calendar-day slices, widen provider queries when necessary, and discard
     results outside each exact slice by `last_edited_time`. Paginate each slice and query variant
     through every `next_cursor`/`has_more` (or equivalent), then build one global map by page id
     across all slices and pages before fetching each unique page once. Never call the
     first result page complete coverage.
   - **A capped day slice is not coverage: partition it.** The hosted Notion connector's
     `notion-search` returns at most 50 results with no `next_cursor`, and its
     `last_edited_date_range` filter takes whole (UTC) dates, so a busy day cannot be paged or
     split into hours. One bulk edit pass (an AI, MCP, or automation run over a database) can fill
     all 50 results with rows of one data source and crowd out every other page edited that day.
     Pass `page_size` at its maximum (50) on every slice and partition query; a smaller default
     would hide the cap. A day slice counts as **capped** when it returns `page_size` results or
     reports more results than it returned. A query whose date range spans more than one UTC
     date (the default 36-hour window does) is first split into one query per UTC date, with hits
     filtered to the exact window; only a single-date slice that is still capped is partitioned.
     Partition each capped day slice, in this order, stopping at the first level that leaves no
     part capped:
     1. **By teamspace.** Call `notion-get-teams`, then rerun the day slice once per
        `teamspace_id`. A teamspace slice under the cap is complete for that teamspace. Pages
        outside every teamspace (private pages, or every page when the workspace has no
        teamspaces) are not covered by this level: for them, run level 3 on the unscoped day
        slice even when every teamspace came back under the cap, or record them in the residual
        gap.
     2. **By data source.** For a teamspace-day still capped, group its results by parent data
        source. Enumerate each data source that fills most of the results with
        `notion-get-version-changes`, passing its `collection://` URL with `start_time` and
        `end_time` set to the day slice bounds. Its output lists every changed row with
        contributors, edit source (`mcp`, `notion_ai`, `database_automation`, or similar), and
        exact timestamps, and is not capped at 50. If a response is too large to return, bisect
        the time range and enumerate both halves. Stop bisecting only when an interval can no
        longer be split at the connector's time resolution (many rows changed at one timestamp):
        record that data source and interval as a `coverage gap` and go on.
     3. **By editor set.** Rerun the still-capped slice with `edited_by_user_ids` set to the
        workspace members from `notion-get-users` other than the bulk authors found at level 2,
        always including the owner. While a response is still capped, halve the editor list and
        query both halves. A single editor whose query is still capped cannot be split further:
        stop there and record that editor, teamspace, and date as a `coverage gap`. Then query the
        excluded bulk authors on their own (`edited_by_user_ids` set to them), split the same way:
        level 2 enumerated only their dominant data sources, so their edits anywhere else are
        covered only by this query. Every part still capped here is in the residual gap, even when
        all the other parts came back under the cap. The `notion-get-users` roster can also miss
        editors (guests, integrations, former members); edits by editors outside the roster and
        outside the enumerated data sources are not covered by any query, so a day slice completed
        at level 3 always records them as a residual `coverage gap`.

     Record in `## Coverage` (`scanned:`) which level made each day slice complete. Whatever is
     still capped after level 3 is the residual `coverage gap`, named by teamspace, date, and
     editor set (for example, a single editor's capped day, the bulk authors' edits outside the
     enumerated data sources, or editors outside the roster).
   - **Always enumerate declared bulk sources.** For every data source in `notion_bulk_sources`
     (Step 0), call `notion-get-version-changes` over each day slice of the window whether or not
     search was capped, bisecting as level 2 does, with the same stopping rule. For each bulk
     source and day slice, also call it with `authors` set to `["user://<owner's Notion user id>"]`: that
     returns the owner's own edits with exact timestamps, the strongest close signals, and
     stays small on a bulk day. Merge every row these calls return, and every row level 2
     enumerated, into the global map by page id, deduplicated against search results. Count bulk
     rows as noise by author and edit source in `## Filtered as noise` (for example, "212 rows
     edited by X via MCP"); a row with an owner mention or an owner-authored edit is fetched and
     classified like any page in the map. Raise an action item from a bulk row only when the row names the owner with an
     explicit ask, or when the owner is its author and the edit fulfills a captured request. For
     rows enumerated this way, the version-changes output is the page-edit history with actor ids
     and timestamps, so the edit-history gap below does not apply to them.
   - **Discover comment-only activity independently when possible.** A comment or resolution may
     not change its parent page's `last_edited_time`, so page search alone cannot prove comment
     coverage. On every run, add the **comment watch list** to the global map: every page id in
     the `↳ thread:` fields of the `notion.md` digests from the last 14 days, every page in
     `notion_watch_pages`, and (already there) every page fetched this run. The next bullet reads
     comments once per unique page in the map, so a watched page's comments are read whether or
     not it was edited, and never twice. If the connector also exposes a read-only,
     workspace-wide comment/activity listing, enumerate and paginate it over the same bounded
     slices and add every referenced page id to the global map. Otherwise write `notion.md` as
     partial and record this explicit `coverage gap`: comment-only activity on pages neither on
     the watch list nor returned by the last-edited search was undiscoverable for the full window.
     Preserve positive page/comment hits, but never use this partial scope as negative evidence.
   - **Fetch page and comment context read-only.** For every page in the global map, call
     `notion-fetch`, then `notion-get-comments` with resolved threads included. Paginate comments
     to exhaustion too. Also enumerate page-edit history/activity with actor ids and timestamps
     when a read-only connector surface exposes it. If the connector returns only the current
     `last_edited_by`/`last_edited_time` and cannot provide exhaustive page-edit history with actor
     ids and timestamps, preserve positive current-editor hits but record page-edit history for the
     full window as a `coverage gap`; an overwritten owner edit must not disappear behind a later
     editor while `notion.md` claims complete coverage. Keep page id/URL, edit timestamp/actor,
     discussion id, comment timestamp, author id, mention targets, reply ancestry, resolved state,
     resolver actor id, and resolution timestamp as provenance. If a resolved thread exposes only
     its current state without the resolution actor/resolver and timestamp, preserve the positive
     candidate but record resolution provenance for that page and time range as a `coverage gap`;
     do not attribute the resolution to the owner. Emit only events inside the exact window, but
     retain later replies, resolutions, and reversals through read time when they can suppress an
     in-window candidate. If any page's edit history or comment pagination cannot finish, record
     that page and remainder as a `coverage gap`. Summarize one level up; never paste page or
     comment bodies.
     Reconcile resolution/reopen activity in chronological order when that history is available.
     A resolution is a close candidate only while the discussion's current state is still
     resolved and no later reopen or reversal supersedes it. Discard an earlier resolution after
     a reopen; a later owner resolution with its own actor and timestamp may become the new
     candidate. If reversal history is unavailable, retain a currently resolved event only as an
     inconclusive positive candidate under the resolution-provenance gap, not as a recommendation
     to close a vault Task.
     Apply the communication-loop invariant to comment requests too: a later substantive owner
     reply tied by ancestry and request context supersedes the earlier open comment even if the
     discussion remains unresolved; a later new request is independent.
   - **Open-loop signals:** an unresolved comment by another user that mentions the owner or asks
     them for action and has no later substantive owner reply, or a loop-relevant page
     edit/automation update that creates a review or
     approval request for them. **Close-loop signals:** the owner's own reply or resolution — for
     a resolution, its resolver stable user id and resolution timestamp must identify the owner in
     the window — or their own page edit that substantively fulfills a captured request. An edit is
     not a close merely
     because `last_edited_by` is the owner: tie it to the request/comment context, and do not infer
     overwritten edit history when the connector exposes only the latest editor.
   - Write the standard digest to `Inbox/comms/<date>/notion.md`. Put the Notion page id/URL in
     the unchanged `↳ thread:` field and the discussion/comment id plus actor/event type in
     `↳ signal:` so phase 2 can re-read the page and comments without searching. Never call
     `notion-create-*`, `notion-update-*`, `notion-move-pages`, `notion-duplicate-page`,
     `notion-create-comment`, or another write tool.

7. **Classify every surviving item into exactly one bucket:**
   - **Action item** — opens or closes a vault loop. Extract per the format above; do the
     best-effort match to an existing vault note (search `Ops/Tasks/`, `Atlas/People/`,
     `Atlas/Letters/`, `Ops/Followups/` by person name + subject keyword, the way
     `observe-task-actuals` triangulates) and name the *likely* target — but apply nothing.
   - **Thread worth routing** — substantive content that should become a typed note: name the
     handoff skill (`ingest-source` for a decision/discussion thread, `ingest-person` for a new
     correspondent, `create-task` for a concrete new action).
   - **Noise** — everything else. Count it; one line in `## Filtered as noise`.

   **Standing FYI rules come first.** Before classifying an incoming request (an item that would
   open a loop) as an action item, check it against the standing FYI rules from
   `_config/overrides.md` `## Comms capture` (Step 0). A typical rule: a teammate said they are
   adding pages that ask the owner for information, that no action is needed yet, and that they
   are flagging it in case the owner's agents pick it up. An item that matches a rule goes under
   `## Threads worth routing`, tagged `[standing FYI: <rule>]`, never under `## Action items`,
   until the rule lifts. A rule lifts only on a date it names or when the owner removes it from
   `## Comms capture`; a message saying "now it needs action" is captured as a new request, not as
   a lift. Give each deferred item two locator lines: `↳ thread:` (the parent: email thread id,
   Slack conversation id, Notion page id, or Jira issue key) and `↳ request:` (the event itself:
   email message id; Slack conversation id plus message ts; Notion discussion/comment id, or for
   a page edit the page id plus its edit timestamp; Jira comment id, or for an assignment,
   transition, or field mention the issue key plus its changelog/history id, or for a mention
   in an issue's initial fields the issue key plus `created` and the field id). The rules never
   suppress the owner's own close signals. Without these rules, every one of those pages would become a task.

   **Carry deferred FYI items forward until they are resolved.** A deferred request may see no
   new activity after its rule lifts, so the scan window alone would never revisit it. On every
   run, read the `[standing FYI: …]` entries of the most recent prior digest for the same source
   (they carry every deferral still open, however old) and merge them with this run's new
   deferrals, deduplicated by `↳ request:`. For each one:
   - If its rule has lifted (its date has passed, or it is no longer in `## Comms capture`),
     re-read the request through `↳ request:` and `↳ thread:`, apply the communication-loop
     invariant through read time, classify it normally in this digest, and do not carry it
     forward again. This is the one exception to the in-window rule of Steps 3-6: a lifted
     deferral is emitted even though its event predates the window, with its original event
     timestamp in `↳ signal:` and `lifted: <date or rule removed>` added to that line. If the re-read fails, keep carrying it forward and record a `coverage gap`.
   - If a later owner reply or resolution has superseded it, retire it: list it once under
     `## Filtered as noise` as resolved, and do not carry it forward.
   - Otherwise copy it unchanged into this digest's `## Threads worth routing`, so it stays
     pending.

   Carry pending entries forward in every digest written for the source, including a partial
   digest for an unavailable source (Step 2), so the chain never breaks. One request therefore
   yields at most one action item, and no deferral ages out unseen. If a prior digest cannot be
   read, record "deferred FYI items not carried forward from <that digest's path>" as a
   `coverage gap`, and copy that gap forward too. Every later run retries reading each digest
   named in such a gap, recovers its pending entries, and drops the gap once it succeeds.

8. **Write the per-source files (idempotent).** First, run the **completeness self-check for every
   enabled source or stream**. Retry a recoverable gap before writing; if auth, rate limits, tool
   failure, or time prevents completion, still write the digest as partial rather than losing the
   successfully captured material:
   1. Is there a coverage plan for every direction/query, with bounded calendar-day slices for a
      window over 2 days? Were all planned slices attempted?
   2. Was every slice **paginated to exhaustion**? A capped first page is not coverage. If not,
      does `## Coverage` say `status: partial` and identify the direction, un-scanned time
      range/slice, reason, and next cursor/token (when one exists) as a `coverage gap`?
   3. For Slack, did the author-search use `after:<window_start date − 1 day>` rather than the
      window's own date, and did `slack_read_channel` cover every distinct conversation ID the
      search surfaced and every conversation in `slack_always_read`? If not, retry Step 4 or
      record the exact unscanned remainder as a gap.
   4. For Jira, did identity + `cloudId` resolution succeed, did the unfiltered updated-set query
      and every JQL slice paginate to exhaustion, and did classification use exhaustive
      changelog/comments through read time plus mention-bearing field changes with event authors
      and timestamps? Did later owner replies suppress the requests they fulfilled? If not, retry
      Step 5 or record the exact un-scanned remainder as a gap.
   5. For Notion, did user identity resolution succeed; did page search, independent comment
      discovery (when supported), per-page comment reads, and available page-edit history paginate
      to exhaustion; and did close classification use actor + request context? If exhaustive edit
      history with edit actors/timestamps is unavailable, is the full-window page-edit-history
      scope recorded as a gap? If resolution provenance lacks a resolver actor or resolution
      timestamp, is that page/time range recorded as a gap? If no independent comment discovery
      exists, was the comment watch list read, and is the remaining comment-only scope explicitly
      recorded as a coverage gap? Was every capped day slice partitioned (teamspace, then data
      source, then editor set), with the completing level recorded and any residual cap named by
      teamspace, date, and editor set? Was every `notion_bulk_sources` data source enumerated
      with `notion-get-version-changes`? If not, retry Step 6 or record the exact un-scanned
      remainder as a gap.
   6. Does the digest contain any completeness claim — "quiet", "no DMs besides X", "nothing from
      Y" — resting on a search result or a partial scan? Verify it with the source read or delete it.
   7. Sanity-check the magnitude against the window length and this user's activity. **Three
      messages for a workday is a bug, not a quiet day.** An implausible count requires another
      pass or an explicit coverage gap; nothing inside a truncated digest looks wrong by itself.

   Apply the same self-check to any additional enabled provider scan supplied by the vault:
   bounded slices or cursor exhaustion, never a first-page assumption,
   and an explicit un-scanned remainder whenever coverage is partial.

   Then: `mkdir -p Inbox/comms/<date>` once. For each source: if
   the file already exists, **Read it first**; if it looks hand-edited or annotated below the
   generated sections, preserve that content and regenerate above a clear
   `<!-- regenerated <datetime> -->` marker rather than clobbering. Otherwise overwrite in place
   (the file is a derived view of the day's comms — a re-run reflects the latest state). Never
   write a second dated file or a duplicate digest.

9. **Log once.** Append one line to `log.md`:
   ```
   <datetime> — agent:capture — capture — Inbox/comms/<date>/ — capture-comms: <A> action items (email <E>, slack <S>, notion <N>, jira <J>), <R> to route, <F> filtered
   ```

## Phase 2 hook

This skill is the **capture half** of the [[Daily comms digest and automated loop-closing]]
idea. Phase 2 — a *separate* `reconcile-from-comms` skill (propose-only, manual review, modeled
on the daily-briefing §0 "State confirmation needed" pre-flight) — is the half that mutates
vault state.

**The handoff contract has two operational sections: `## Coverage` and `## Action items`.** Phase 2:
1. Reads the enabled capture streams from `_config/sources.md`, then globs
   `Inbox/comms/<date>/*.md`. **Ignore stale digests from disabled sources:** exclude the whole
   file before parsing either `## Coverage` or `## Action items`, using `source:` frontmatter and
   the filename stem as the legacy fallback. This preserves the file on disk without letting its
   old coverage or action items affect the current run.
2. Parses `## Coverage` from the remaining enabled-source files first. It carries any partial
   source, direction, and un-scanned range forward as inconclusive rather than negative evidence.
3. Parses each `## Action items` block (the checkbox + `↳` format above is the item schema).
4. For each item, resolves `likely target` to a real note and proposes the `suggested action`
   (close Task, flip Letter `drafting→submitted`, bump Person `last_contact`/`next_touch`, mark
   Followup `acted_on`).
5. Auto-applies only the trivial/reversible ones (bump `last_contact`, mark a Followup); surfaces
   the consequential/irreversible ones (close a p1 Task, flip a Letter to submitted, anything
   needing a final Work-log narrative) for explicit user confirmation before applying.

Phase 1 (this skill) **never** does step 2 or 3. It only produces step 1's input.

## What this skill never does

- Edit any typed note; close/advance any Task; flip any status; bump `last_contact`/`next_touch`;
  mark a Followup `acted_on`; touch a Letter. (All phase 2.)
- Send / draft / react-to / schedule / mark-read any email or Slack message; create / update /
  move / duplicate / comment in Notion; or create / edit / transition / comment on / add worklogs
  to any Jira issue.
- Quote full private message bodies, or detail sensitive (HR/legal/medical) content.
- Lower a note's sensitivity, or write anything outside `Inbox/comms/<date>/` + one `log.md` line.
- Create Person/Source/Task notes — it *proposes* them in `## Threads worth routing` for the
  named ingest skill to create.

## Related

- `_config/sources.md` — the per-stream enable/disable config and the capture lists
  (`slack_always_read`, `notion_bulk_sources`, `notion_watch_pages`) this skill reads in Step 0.
- `_config/overrides.md` `## Comms capture` — optional standing FYI rules read in Step 0 and
  applied in Step 7.
- [[cv-scan]] — the propose-only-from-mail pattern this mirrors.
- [[email]] — the broad-search technique + Gmail query cheat-sheet this reuses.
- [[triage-inbox]] — consumes `Inbox/` items, including the `## Threads worth routing` entries.
- `Daily comms digest and automated loop-closing` (idea) — full design rationale + phase 2 spec.
- Memories: `feedback_gmail_search_technique` (search broadly first), `feedback_gmail_mcp_stale_reads` (search index can lag reality — confirm with `get_thread`).
