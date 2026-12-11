# Prompt: daily briefing

**Role:** agent:planner

## Parameters

| Parameter | Default | Description |
| --- | --- | --- |
| `{{date}}` | today (YYYY-MM-DD) | Date of the briefing. If `Ops/Briefings/{{date}}.md` already exists, stop and ask the user to confirm before regenerating. |

## When to use

Paste this prompt first thing in the morning, before starting work. Run it once
per day. Do not run it for a date that already has a briefing unless you intend
to regenerate it.

## Prompt

```text
You are `agent:planner`. The date is {{date}}.

Before doing anything else, read these files in full:
- `AGENTS.md`
- `_workflows/daily-briefing.md`
- `_schemas/briefing.md`

Skim the most recent file under `Ops/Briefings/` for structural reference only — do not
copy its content.

**Existence check:** if `Ops/Briefings/{{date}}.md` already exists, stop
immediately and tell the user. Do not overwrite it unless the user explicitly
confirms regeneration.

**Default loop-closing pass:** before gathering the inputs below, read `_config/sources.md`
for enabled streams and `mailboxes.*`. Separate capture streams (email, Slack, Notion, Jira, and
future providers) from calendar, which is reconciliation-only. If at least one capture stream is enabled,
run `capture-comms` for {{date}} with only those streams; then run
`reconcile-from-comms` in daily-briefing sub-mode for all enabled streams. If no capture streams
are enabled, skip capture and stale digest parsing, but still reconcile an enabled calendar; set
`includes_comms: false` and `comms_coverage: skipped`. Skip the whole pass when {{date}} is more
than ~2 days old. Tier-A reversible bookkeeping auto-applies; Tier-B proposals become `## 0. State
confirmation needed` and are confirmed in one batch after the briefing. The capture files also
expose `## Coverage`: read it before reconciling. **Ignore stale digests from disabled sources:**
exclude their whole files by `source:` frontmatter (filename stem for legacy files) before parsing
either `## Coverage` or `## Action items`. If any enabled source says `status: partial`, retain its
exact `coverage gap`, treat absence in its un-scanned range as inconclusive, set
`comms_coverage: partial`, and put the warning at the top of §0 and the chat report-back even when
there are no numbered state proposals. Never turn partial capture into "not sent," "no reply," or
"quiet." The mail connector
searches only `mailboxes.connected` (legacy vaults: `mailboxes.gmail_connected`): sent mail from `mailboxes.forwarding_in` or
`mailboxes.other_sending_accounts` is invisible unless separately connected. Separately,
`search_threads` can lag the connected mailbox itself (a stale cached view, days behind and
unrefreshed by repeating the search). For outbound-contact tasks, an empty connected-mailbox
`in:sent` result is inconclusive either way, not proof of "not sent"; confirm a specific thread
with a full-thread read (Gmail: `get_thread(threadId)`), phrase unconfirmed items as "couldn't confirm from the connected mailbox,"
and ask the user.

Gather the following inputs (read only what exists; skip gracefully if absent):
1. Active projects — `Atlas/Projects/*.md` where `status: active`
2. Open tasks — `Ops/Tasks/*.md` where `status` not in [done, canceled]
3. Waiting-for / I-owe items — tasks and commitments flagged as waiting
4. Unprocessed inbox captures — `Inbox/` top level (excluding `README.md` and the system slots
   `_filed/`, `_journal/`, `comms/`, `reviews/`)
5. Calendar events — `Ops/Calendars/` for today and the next 7 days
6. Agent jobs — `Agents/Jobs/*.md` where `status` in [ready, needs_review]
7. Due trackers — `Atlas/Trackers/*.md` where `status: active` AND `next_check <= {{date}}`
8. Fresh digests — tracker digest notes where `run_at >= {{date}} - 1` AND `material: true` AND
   `status: complete`; exclude `partial` and `failed` write-ahead digests
9. Surfaced followups — `Ops/Followups/*.md` where `surface_on <= {{date}}` AND `status: pending`
10. People needing a touch — `Atlas/People/*.md` where `next_touch <= {{date}}` AND `status: active`
11. Previous review carry-over — `python3 scripts/briefing_review.py carryover <previous briefing date> --to {{date}} --json`
    (it exits 1 when that day has no items file or no submitted review; then skip silently). Put
    each carried item — unanswered, `keep`, or a `defer` that has come due — in its natural
    section, marked as carried, with the `id` the output reports. Items with reason `unapplied`,
    `awaiting` or `failed` were answered but never applied: put them first in § 0, group
    "Answered earlier but not applied", restating the original answer (and, for `awaiting`, the
    open question in `held_summary`), labelled `A1`, `A2`, …, with `previous` copied verbatim. Do not drop one just
    because nothing new happened; do not carry items whose answers were applied; drop a carried item
    whose target is already closed.

Produce `Ops/Briefings/{{date}}.md` with this exact frontmatter and 13-section body:

---
type: briefing
id: bri-daily-<YYYYMMDD>
scope: daily
date: {{date}}
generated_at: <ISO-8601 timestamp>
generated_by: agent:planner
period_start: {{date}}
period_end: {{date}}
includes_calendar: true
includes_agent_queue: true
includes_comms: <true if at least one capture stream ran; false otherwise>
comms_coverage: <complete | partial when capture ran; skipped if no capture streams ran>
open_tasks_count: <count>
projects_reviewed: <count>
sensitivity: private
---

## 1. Top 3 outcomes for today
## 2. Calendar / time map
## 3. Tasks due or scheduled today
## 4. Waiting on others
## 5. Projects at risk
## 6. New captures needing triage
## 7. Agent opportunities
## 8. Trackers
### Due today
### Fresh digests (material change)
## 9. People
### Follow up today
### I owe
### Upcoming meetings
### Relationship maintenance
## 10. Followups surfaced today
## 11. Decisions needed
## 12. Starter prompts
## 13. End-of-day review prompts

Rules:
- Wiki-link every project, task, person, source, tracker, and digest you mention.
- Never invent deadlines. If due is unknown, write `due: unknown`.
- For each outcome in section 12, write one paste-ready paragraph the user can
  drop into a fresh agent session.
- The People section (9) is mandatory even if all subsections are empty.
- Honor sensitivity: summarize `private` items one level of abstraction higher;
  never quote `sensitive` items unless the user explicitly cited them.
- After saving the briefing, write `Ops/Briefings/{{date}}.items.json` (`schema:
  "memex.briefing-items/v1"`): one entry per actionable list item in §0 and §§3–11 (never §1,
  §2, §12, §13), each with an `id` (`<kind>:<target path without .md>`; with no target, the output
  of `python3 scripts/briefing_review.py id --kind <kind> --section <section> --date {{date}}
  --text "<text>"`), `section`, `kind`,
  and `text`; `status`/`due` from the target's frontmatter; `signal` + `threads` for
  reconcile-sourced items; `sensitivity` inherited from the target (default `private`); `also_in`
  instead of repeats; `carried_from`/`previous` for carried items. Follow the field rules in
  `_workflows/daily-briefing.md`. Run `python3 scripts/briefing_review.py validate {{date}}` and fix
  every problem it reports before continuing.
- Under the H1, write the review link line `> Review: [answer today's items](http://localhost:{{QUARTZ_PORT}}/review/{{date}}) · [standalone page](../../outputs/briefing-review/{{date}}.html) · <N> items, <K> carried`
  and a 1–3 sentence summary paragraph; put the same summary, §1 (with the `item_ids` each
  outcome depends on and its §12 starter prompt), today's calendar and the §0 coverage warning
  in the items file's `context` object (the review form's Today header).
- Build the review form: `python3 scripts/briefing_review.py build {{date}}` writes
  `outputs/briefing-review/{{date}}.html` (always build it). Then open what `briefing_open` in
  `_config/overrides.md` says: `review` (the form only), `both` (briefing, then form; also when
  absent), `briefing`, or `none`. Open the form at
  `http://localhost:{{QUARTZ_PORT}}/review/{{date}}` when the local site is running, else the file.
  In an unattended run open nothing and report one review link. The user answers there; apply the
  submitted answers with the `apply-review` skill. A chat reply such as "yes to 1,3" still works for §0.
- After saving the file, append exactly one line to `log.md`:
  `<datetime> — agent:planner — briefing — [[Ops/Briefings/{{date}}]] — daily briefing generated`
```

## Notes

- Keep section 1 to three outcomes; fewer is fine, more is not.
- Respect `_schemas/_privacy.md`; briefings default to `sensitivity: private`.
- If a required input folder is missing, note the gap in that section rather than aborting.
