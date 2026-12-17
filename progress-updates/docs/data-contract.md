# Data contract

A project's progress data is a folder of JSON and CSV files in the project's own repository,
`docs/progress/` by default. The skill writes it, the `progress-updates` command checks it and
builds the pages from it, and nothing else edits it. Git is the store: every change is a commit, and
published updates are never edited.

```text
docs/progress/
├── project.json          # settings: name, client, dates, Linear and Folio addresses
├── plan.json             # the approved plan: groups, tasks, sub-tasks, milestones, deliverables
├── decisions.csv         # the client decision record (CDRs)
└── updates/
    ├── draft.json        # this week's update, edited until it is published
    └── published/
        └── <YYYYMMDDTHHMMSSZ>.json   # frozen updates, one per steering committee
```

All text is UTF-8. Dates are exactly `YYYY-MM-DD`; timestamps are exactly `YYYY-MM-DDTHH:MM:SSZ`
(UTC). IDs are lowercase letters, digits and hyphens. A value the data should supply is never
defaulted: a missing or malformed field fails `progress-updates check` with the field's path. The
check runs in stages (project, plan, decision record, published updates, draft) because each relies
on the one before, and it lists every problem in the first stage that has any.

## project.json

| Field | Rules |
| --- | --- |
| `schema_version` | `2` |
| `id` | The project's ID, used in file and page names |
| `name` | The client-facing project name, such as "Booking assistant" |
| `client` | The client's name as the page shows it, such as "Harbour & Vale" |
| `start`, `end` | The engagement's first day and its handover date. The plan's week grid runs between them. |
| `linear_workspace_url` | Issue links are built as `<this>/issue/<ID>`. Internal page only. |
| `linear_project_url` | Internal page only |
| `folio` | Optional. `internal_page_id` and `client_page_id`, once the Folio pages exist |

## plan.json: the approved plan

The plan is owned by the team, not by Linear. A refresh only works out statuses against it. Its
wording, order and dates change only when the person running the skill approves the change in the
grilling, because rebuilding the structure from Linear titles has dropped and reworded agreed items
in the past.

```json
{
  "schema_version": 2,
  "groups": [
    {
      "id": "assistant",
      "name": "Assistant",
      "tasks": [
        {
          "id": "answer-engine",
          "name": "Answer engine",
          "start": "2027-01-18",
          "end": "2027-03-26",
          "changes": [
            {"on": "2027-02-05", "start_was": "2027-01-18", "end_was": "2027-03-12",
             "reason": "Test accounts arrived three weeks late."}
          ],
          "subtasks": [
            {"id": "answer-rules", "name": "Agree what the assistant may answer", "issues": ["BA-4"]}
          ]
        }
      ]
    }
  ],
  "milestones": [
    {"id": "release-1", "name": "Release 1", "detail": "Answer engine", "date": "2027-03-15", "when": "Mid-March"}
  ],
  "deliverables": [
    {"id": "data-map", "name": "Booking data map", "from": "unity", "due": "2027-01-29",
     "task": "map-booking-data", "issues": ["BA-2", "BA-3"]},
    {"id": "testers-named", "name": "Early testers named", "from": "client", "owner": "Team leads",
     "due": "2027-02-05", "issues": []}
  ]
}
```

- **Decision owners** (`decision_owners`, optional) say who to go to for each kind of decision, as
  agreed with the client at setup: `{"area": "Screen designs", "owner": "<name>", "consulted":
  ["<name>", ...]}`. The Decisions tab shows them as a table so both sides know who decides what.
- **Groups** are the Gantt's row headings, in the order shown. A plan has at least one group, and
  each group at least one task.
- **Tasks** are the bars. `start` and `end` are inclusive dates inside the engagement. `changes` is the
  task's re-planning record, oldest first: each entry keeps the dates before the change and why it
  changed, so the page can show the original plan against the current one. The first entry's
  `start_was` and `end_was` are the baseline. Once an update has been published, a task whose dates
  differ from that update's plan must have a new `changes` entry holding the published dates, or the
  check fails: a date never moves without its reason.
- **Sub-tasks** are client-facing outcomes. `name` is written for a client reader, never a Linear
  title. `issues` lists the Linear issue IDs that prove it, and may be empty only when this week's
  update holds a status override for it.
- **Milestones** are dated points: releases, stage gates, handover. `detail` is an optional short
  line shown under the name ("Answer engine"). `when` is an optional display form ("Mid-March") for
  a date the team has only agreed roughly; `date` still places it.
- **Deliverables** are things handed over. `from` is `unity` or `client`. `due` is the agreed date,
  or `null` when no date has been agreed, which the page shows as "No date agreed"; the key is never
  left out. `when` works as for milestones and needs a `due` date. A client deliverable carries an
  `owner` (a name or a role, as the team presents it). `task` optionally ties it to a task.
  `issues` follows the sub-task rule.

## decisions.csv: the client decision record

One row per decision the client makes or has to make. The file is required; a project with no
decisions yet has the header row only. Every field is double-quoted, and a byte-order mark (as
Excel saves) is accepted.

Rows are never deleted. To reverse a decision, its row becomes `reopened`, keeping what was decided,
and a new row, `open` until it is decided again, names it in `supersedes`. Only a `reopened` row can
be superseded, and a row cannot supersede itself. `withdrawn` marks a decision that is no longer
needed. The page lists `open` rows as decisions needed; the others are the record.

The record exists to hold decisions to account. Each row names one owner; a decision recorded as
decided by someone else is flagged on the page. A row that reverses an earlier decision is a
**change**: it records who asked for it, when, and the extra work it caused, and the page totals
changes and extra days. A change asked for after the gate where the reversed decision was fixed
(its `locks_at` milestone) is flagged as a late change. Extra work is counted in days, never money:
the client can read this file, and the commercial conversation quotes it.

| Column | Values |
| --- | --- |
| `id` | `CDR-1`, `CDR-2`, ... never reused |
| `status` | `open`, `decided`, `reopened`, `withdrawn` |
| `title` | The question, short: "Which booking details the assistant may show" |
| `decision_owner` | The one person accountable for the decision, named as the team presents them |
| `consulted` | People asked for their view before it was decided, separated by semicolons, or empty |
| `needed_by` | The date the plan needs it by, or empty when none has been agreed |
| `unlocks` | What waits on it |
| `options` | The options still open, separated by semicolons, or empty until they are set out |
| `decision` | What was decided. Required when `decided` or `reopened`; empty while `open` |
| `decided_on` | The date it was decided. Required when `decided` or `reopened`; empty while `open` |
| `decided_by` | Who decided it. Required when `decided` or `reopened`; empty while `open`. Written the same way as `decision_owner`, since a difference is flagged |
| `locks_at` | The stage gate at which it is locked, matching a milestone ID, or empty |
| `reopen_if` | What counts as a late change worth reopening it, or empty |
| `source` | Where it was agreed: a meeting and date, an email, a document |
| `supersedes` | The CDR it replaced, or empty |
| `requested_by` | On a change only: who asked for it. Required on a change |
| `requested_on` | On a change only: the date they asked. Required on a change |
| `rework_days` | On a change only: working days of extra work it caused, such as `3` or `1.5`, or empty until estimated |

## updates/draft.json and published updates

An update is this week's view of the plan: statuses, the story for the client, and the blockers,
risks and questions. A draft is edited until it is published. Publishing freezes it: the command
adds the publication time and copies in the plan and the decision record as they stood, so a past
update always shows the plan it was written against. A published update is checked only against
its own frozen plan, so a later change to the plan or the engagement dates never invalidates it.

Updates form a chain: each one's `compared_to` names the publication just before it (null only for
the first), its `as_of` is not earlier than that publication's, and a published file's name is its
`published_at` in the form `YYYYMMDDTHHMMSSZ`.

| Field | Rules |
| --- | --- |
| `schema_version` | `2` |
| `kind` | `progress-update` |
| `state` | `draft` or `published` |
| `as_of` | The date the update describes. The page's "today" line sits here. |
| `generated_at` | When the sources were read |
| `published_at` | Null in a draft; set by `publish` |
| `compared_to` | The previous publication's `id` and `published_at`, or null for the first update |
| `headline` | One sentence, change first |
| `changes` | Up to three `{summary, why_it_matters}` items: what moved since the last update and why it matters to the client |
| `issue_states` | Every Linear issue the plan names, mapped to its Linear state type: `triage`, `backlog`, `unstarted`, `started`, `completed`, `canceled`, `duplicate` |
| `overrides` | Status the team sets where Linear cannot show it: `{"<sub-task, deliverable, task or milestone id>": {"status", "reason", "since"}}` |
| `blockers` | `{id, summary, side, owner, since, holds_up, deliverable, why_it_matters}`. `side` is `client`, `unity` or `third_party`. `since` is not after `as_of`. `holds_up` lists task IDs. `deliverable` optionally names the client deliverable it is waiting for, so the page shows it on that deliverable; several blockers may name the same one, and none may name a deliverable that is complete. |
| `risks` | `{id, summary, impact, mitigation, owner}` |
| `questions` | `{id, question, answer_owner, unlocks}` |
| `plan`, `decisions` | Published updates only: the plan and decision record as they stood |

### How statuses are worked out

- A **sub-task** or **deliverable** with an override takes the override. Otherwise it takes its
  issues: `completed` when every live issue is completed, `in_progress` when any is started or
  completed, `not_started` otherwise. Cancelled and duplicate issues are ignored, and an item whose
  issues are all cancelled fails the check until the team decides what it shows.
- A **task** with an override takes it. Otherwise it is `completed` when every sub-task is,
  `blocked` when any sub-task is blocked, `not_started` while no sub-task has moved, and
  `in_progress` otherwise. A task with no sub-tasks needs an override.
- A **milestone** is `completed` only by override; otherwise the page shows its date.
- Statuses are `not_started`, `in_progress`, `completed` and `blocked`. `blocked` comes only from an
  override, directly or through a blocked sub-task.
- The page adds two flags it works out from the dates: a task is **late** when its end date is
  before `as_of` and it is not complete; a deliverable is **overdue** on the same test. A task named
  in a client blocker's `holds_up` is **waiting on the client**.

Every status shows as words beside its colour.

## The pages

`progress-updates build` writes two self-contained HTML files from the folder:

- **client**: the latest published update only. It is built from published data, so an unfinished
  draft never stops it.
- **internal**: the draft if there is one, otherwise the latest published update. It adds Linear
  links, an "Internal" and a "Draft" marker, and the reason for every status the team set by hand.
  An unfinished draft stops this page, and `build` lists why.

The client page carries everything in the update and the plan except Linear issue IDs and
addresses and the reasons for hand-set statuses. Everything else is written for the client to read:
names, re-planning reasons, every blocker (whichever side), risks with their mitigation, open
questions and where each decision was agreed. Write those fields for a client reader.

Both pages carry a summary of every published update for the History tab: what moved each week and
how each task's dates have changed against the original plan.
