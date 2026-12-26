# Data contract

A project's progress data is a folder of JSON files in the project's own repository,
`docs/progress/` by default. The skill writes it, the `progress-updates` command checks it and
builds the pages from it, and nothing else edits it. Git is the store: every change is a commit, and
published updates are never edited. Client decisions and key dates are not kept here: each update
holds a snapshot of the project's registers (see "The registers").

```text
docs/progress/
├── project.json          # settings: name, client, dates, Linear and Folio addresses
├── plan.json             # the approved plan: groups, tasks, sub-tasks, milestones, deliverables
├── sources.md            # where this project's facts are found, for whoever runs the update; the command never reads it
└── updates/
    ├── draft.json        # this week's update, edited until it is published
    └── published/
        └── <YYYYMMDDTHHMMSSZ>.json   # frozen updates, one per steering committee
```

All text is UTF-8. Dates are exactly `YYYY-MM-DD`; timestamps are exactly `YYYY-MM-DDTHH:MM:SSZ`
(UTC). IDs are lowercase letters, digits and hyphens. A value the data should supply is never
defaulted: a missing or malformed field fails `progress-updates check` with the field's path. The
check runs in stages (project, plan, published updates, draft) because each relies on the one
before, and it lists every problem in the first stage that has any.

## project.json

| Field | Rules |
| --- | --- |
| `schema_version` | `3` |
| `id` | The project's ID, used in file and page names |
| `name` | The client-facing project name, such as "Booking assistant" |
| `client` | The client's name as the page shows it, such as "Harbour & Vale" |
| `start`, `end` | The engagement's first day and its handover date. The plan's week grid runs between them. |
| `linear_workspace_url` | Optional. Issue links are built as `<this>/issue/<ID>`. Internal page only. A project not tracked in Linear leaves it out; its plan then names no issues, and every status is set by hand as an override |
| `linear_project_url` | Optional. Internal page only |
| `folio` | Optional. `internal_page_id`, `client_page_id` and `brief_page_id`, once the Folio pages exist |

## plan.json: the approved plan

The plan is owned by the team, not by Linear. A refresh only works out statuses against it. Its
wording, order and dates change only when the person running the skill approves the change in the
grilling, because rebuilding the structure from Linear titles has dropped and reworded agreed items
in the past.

```json
{
  "schema_version": 3,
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

- **Groups** are the Gantt's row headings, in the order shown. A plan has at least one group, and
  each group at least one task. A group or task may carry a one-sentence `summary`, shown under its name.
- **Tasks** are the bars. `start` and `end` are inclusive dates inside the engagement. `changes` is the
  task's re-planning record, oldest first: each entry keeps the dates before the change and why it
  changed, so the page can show the original plan against the current one. The first entry's
  `start_was` and `end_was` are the baseline. Once an update has been published, a task whose dates
  differ from that update's plan must have a new `changes` entry holding the published dates, or the
  check fails: a date never moves without its reason. Published entries are never edited or removed; a
  task that moves twice between updates gets two, the first holding the published dates.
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

## The registers: client decisions and key dates

Client decisions and key dates live in the project's registers, written by the mattpocock-skills
skills and kept where the project keeps its records: `main`, or its records branch if it has one:

| Register | Where | Format |
| --- | --- | --- |
| Client decisions (CDRs) | `docs/cdr/register.csv` | `CDR-FORMAT.md`, in mattpocock-skills' `design-decision` |
| Key dates | `docs/cdr/key_dates.csv` | `KEY-DATES-FORMAT.md`, beside it |
| Design decisions (DDRs), for built status | `docs/ddr/register.csv` | `DDR-FORMAT.md`, in `domain-modeling` |

This tool never writes them, and stays free of git. Each week the person's agent fetches them, for
example with `git show origin/records:docs/cdr/register.csv`, and passes the files to:

```text
progress-updates records <folder> [--cdr PATH | --no-cdr] [--key-dates PATH | --no-key-dates] [--ddr PATH | --no-ddr]
```

The step reads and checks the registers and writes a snapshot into the draft's `records`:
`{"cdrs": [...], "key_dates": [...], "ddr_built": {"D12": "yes", ...}}`. Each row is kept as the
register holds it, every value text. A register not given counts as empty, but when the draft
already holds rows from it the step refuses unless `--no-cdr` or `--no-key-dates` says the project
really has none, so a forgotten path never empties the page. A file must be UTF-8; one with only its
header row is fine, blank lines and rows of empty fields are skipped, and a byte-order mark (as
Excel saves) is accepted.

`ddr_built` holds the DDRs named in the `ddrs` column of CDRs in force (not `superseded`), with
their `built_production` (`yes`, `partial` or `no`). `--ddr` is needed when any such CDR names DDRs,
unless `--no-ddr` says the project keeps no DDR register; `ddr_built` is then `null`, meaning build
state is not tracked.
The DDR format deletes a DDR when a newer one replaces it, while a CDR's `ddrs` only grows, so a named
DDR takes the build state of whatever now names it in `supersedes`: `yes` or `no` when they all agree,
`partial` otherwise. One that is neither there nor replaced is left out, and `records` names it.

The register never deletes a row, so every CDR id in an update's snapshot must still be in the next
one: `records` refuses a register that lacks a CDR the last published update holds, and `check`
compares the draft with the latest publication and each publication with the one before. A
missing id means the register fetched is not the whole register. Key dates are held to the same rule,
and their `planned_on` never changes, so a slip cannot disappear.

The `records` step, and `check` on every update's snapshot, hold the registers to their formats:

- **CDRs**: the 19 columns in the format's order; `id` is `C` and a number, used once; `status` is
  `open`, `decided` or `superseded`; `raised` is `planned` or `requested`; `subject` and `question`
  are filled in; `deciders` and `decided_by` are JSON lists of `{"name", "role"}`; `decide_by` and
  `decided` are dates when present. An `open` row has no `decision`, `rationale`, `decided` or
  `evidence`, and `decided_by` is `[]`. A `decided` row has a `decision`, a `decided` date and at
  least one decider. `supersedes` and `superseded_by` name other rows and pair up (A's
  `superseded_by` is B exactly when B's `supersedes` is A); a row is `superseded` exactly when it
  has a `superseded_by`, and every chain ends in a current row. `ddrs` is empty or DDR ids
  separated by semicolons, such as `D12;D14`.
- **Key dates**: the 7 columns in the format's order; `id` is `K` and a number, used once;
  `deliverable` is filled in; `planned_on`, and `deliver_on` are dates, `review_by` is a
  date or empty until it is agreed; `reviewers` is
  a JSON list like `deciders`; `status` is `planned`, `delivered` or `reviewed`.

## updates/draft.json and published updates

An update is this week's view of the plan: statuses, the story for the client, the blockers, risks
and questions, the register snapshot and planned leave. A draft is edited until it is published.
Publishing freezes it: the command adds the publication time and copies in the plan as it stood,
so a past update always shows the plan, decisions and leave it was written against. A published
update is checked only against its own frozen plan, so a later change to the plan or the
engagement dates never invalidates it.

`start` begins a draft from the last published update, carrying forward its blockers, risks, questions,
overrides and the leave that has not ended before the new `as_of`. `records` starts null every week, so
last week's decisions are never published as this week's, and `check` fails until the `records` step has run.

Updates form a chain: each one's `compared_to` names the publication just before it (null only for
the first), its `as_of` is not earlier than that publication's, and a published file's name is its
`published_at` in the form `YYYYMMDDTHHMMSSZ`.

| Field | Rules |
| --- | --- |
| `schema_version` | `3` |
| `kind` | `progress-update` |
| `state` | `draft` or `published` |
| `as_of` | The date the update describes. The page's "today" line sits here. |
| `generated_at` | When the sources were read. Giving `tick` the same states again, or reading a register again, does not move it |
| `published_at` | Null in a draft; set by `publish` |
| `compared_to` | The previous publication's `id` and `published_at`, or null for the first update |
| `headline` | One sentence, change first |
| `health` | Optional. The team's own verdict, `{status, reason}`: `on_track`, `at_risk` or `off_track`, and why in one sentence. It is never worked out or carried forward; without it the page shows none |
| `changes` | Up to three `{summary, why_it_matters}` items: what moved since the last update and why it matters to the client |
| `issue_states` | Every Linear issue the plan names, mapped to its Linear state type: `triage`, `backlog`, `unstarted`, `started`, `completed`, `canceled`, `duplicate`, or `deleted` for an issue Linear no longer has |
| `overrides` | Status the team sets where Linear cannot show it: `{"<sub-task, deliverable, task or milestone id>": {"status", "reason", "since"}}` |
| `blockers` | `{id, summary, side, owner, since, holds_up, deliverable, why_it_matters}`. `side` is `client`, `unity` or `third_party`. `since` is not after `as_of`. `holds_up` lists task IDs. `deliverable` optionally names the client deliverable it is waiting for, so the page asks for it once, at the top of the list as needed now, and still says when it is past its date; several blockers may name the same one, and none may name a deliverable that is complete. Only `id`, `summary` and `side` are required. |
| `risks` | `{id, summary, impact, mitigation, owner}` |
| `questions` | `{id, question, answer_owner, unlocks}`; only `id` and `question` are required |
| `records` | The register snapshot the `records` step wrote: `{cdrs, key_dates, ddr_built}` (see "The registers") |
| `leave` | Planned leave, ours and the client's, asked in the weekly grilling: `{id, name, side, start, end}`. `side` is `unity` or `client`; `end` is not before `start`; IDs are unique. Write `name` as the registers write the person, since clashes are found by name. |
| `plan` | Published updates only: the plan as it stood |
| `project` | Published updates only: the project's `name`, `client`, `start` and `end` as they stood, so a later change to `project.json` never alters a published page |

Words the client reads (everything but IDs, `issues`, `issue_states`, `overrides` and the registers'
`tracker_issue`, `ddrs` and links) may not name one of the plan's tracker issues, a Linear address or a DDR id its register holds: `check` refuses
a draft that does. It asks about amounts of money, other trackers' tickets and anything else shaped like a DDR id,
which may be meant. It checks drafts only, since a published update is never changed. Review the wording as well: no
check recognises every sensitive reference, and item IDs are in the client page's data, so keep them neutral.

### How statuses are worked out

- A **sub-task** or **deliverable** with an override takes the override. Otherwise it takes its
  issues: `completed` when every live issue is completed, `in_progress` when any is started or
  completed, `not_started` otherwise. Cancelled, duplicate and deleted issues are ignored, and an
  item whose issues are all ignored fails the check until the team decides what it shows.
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

### How decisions, key dates and leave are shown

- **CDRs** are shown as chains: each current row (one nothing supersedes) with the rows it replaced,
  oldest first. Open chains come first, by `decide_by` with undated ones last, then decided chains,
  latest decision first. An open CDR is **overdue** when `decide_by` is before `as_of`, and **due
  soon** when it falls from `as_of` to 14 days after. Anyone in `decided_by` who is not among the
  `deciders` (names compared trimmed and ignoring case) is shown as deciding **outside** the agreed
  list. A decided CDR is **built** when every DDR it names is built in
  production, **partly** built when any is built or partly built, and **not yet** when all are unbuilt.
  It is **not tracked** when `ddr_built` is `null` or lacks any DDR it names (or it names none): the
  internal page then says the build is not tracked, and the client page says nothing. Each visible prior version counts as one
  **revision**. Only a revision of an agreed decision counts under **Changes after agreement**.
  Rewording an open question or moving its date counts only as a revision. The weekly change
  log describes the two kinds separately.
- **Key dates** are listed by `deliver_on`, with the **slip** in days from `planned_on`. A
  `planned` key date is **late for delivery** (`delivery_overdue`) once `deliver_on` is before
  `as_of`; a `delivered` one is **late for review** (`review_overdue`) once `review_by` is.
  With no `review_by` the page says no review date is agreed.
- **Leave** **clashes** (`kind`, `id`, `text`) with a key date not yet `reviewed` whose
  delivery-to-review window overlaps it, when the person is one of its reviewers (`Review of
  <deliverable>`), and with an open CDR whose `decide_by` falls inside it, when the person is one of
  its deciders (`Decision due: <subject>`). Our own team's leave (`side` `unity`) also clashes with
  a `planned` key date whose `deliver_on` falls inside it (`Delivery of <deliverable>`) and a
  milestone not yet completed whose date does (kind `milestone`, `Milestone: <name>`).
- The chart covers the engagement, original stage dates, reporting date, key dates, open decisions, handovers and leave. Dates that
  several decisions or deliverables share take one mark with a count. A key date is named by the words
  before its first colon where space is short; the table under the chart gives all of them.
- **What the client owes** is one list (`asks`): blockers on their side first, then, once, how many open
  decisions have no agreed decider, then reviews, open decisions and their unfinished deliverables by
  date, then questions. The summary shows the first six and counts the rest.
- **What comes next** (`coming_up`) holds only what is still ahead. Our own dates that have passed are
  counted in one line above it. A stage that ends on the day it hands something over is named once, by
  what it hands over.
- A CDR row that was asked and replaced before any update showed it is left out of the client page's
  history, since the client never saw it. The team's page keeps it.
- **History** lists each CDR row under one kind at most: `changed` for a new row that supersedes
  a decided one, `restated` for one that supersedes a question not yet decided, `decided` for a row that is new and decided or has just become decided, and
  `new_decisions` for any other new row. A question decided since the last update is `decided` even when
  it was reworded first or changed again after. An undecided row replaced before the next update is skipped, and the row
  that replaced it is compared with the last one an update showed. `key_dates` lists every key date that is new or whose
  `deliver_on` or `status` changed: `{id, deliverable, was_deliver_on, deliver_on, was_status,
  status}`, the `was_` fields null for a new one.

## The pages

`progress-updates build` writes three self-contained HTML files from the folder:

- **client**: the latest published update only. It is built from published data, so an unfinished
  draft or plan never stops it.
- **brief** shows the project, client, reporting date, headline and week. Each phase contains only
  its name and stages. Each stage carries its name, its status and its steps' names and states, which stay folded until opened.
  The first four requests follow the published priority order, with an overall request count.
  The page includes no summaries, stage dates, history, decision register or links to other views.
  The client page holds a copy, without the fonts, that its **One-page version** button opens.
- **internal**: the draft if there is one, otherwise the latest published update. It adds Linear
  links, an "Internal" and a "Draft" marker, and the reason for every status the team set by hand.
  An unfinished draft stops this page, and `build` lists why.

The client page carries everything in the update and the plan except Linear issue IDs and
addresses, the reasons for hand-set statuses, and each CDR's tracker issue and DDR ids. Everything
else is written for the client to read: names, re-planning reasons, every blocker (whichever side),
risks with their mitigation, open questions, leave and every cell of the registers shown. Write
those fields for a client reader.

The client and internal pages carry every earlier published update as it stood (`past`), built from its
own frozen data, so one link opens any week. Their history says what moved each week, how many of the
plan's steps were complete (a task with no sub-tasks counts as one step), and how each task's dates
have changed against the original plan.

`build --preview` writes the client page and the brief from a copy of the folder in which the draft has
been published, so what is approved is what is later published; both say "Preview, not published". `build --pdf` prints the client
page and the brief with Chrome or Edge.
