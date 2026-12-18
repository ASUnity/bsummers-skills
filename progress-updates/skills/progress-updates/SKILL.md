---
name: progress-updates
description: Prepare, refresh, approve or present a project's steering committee update, a page with the plan as a Gantt chart, deliverables both ways, the client's decision record (CDRs), blockers and risks, and history, built as an internal page and a client page. Use whenever someone asks for a project update, a steerco or steering committee update, a weekly update, a progress page, a client status view or a delivery briefing, to record or update a client decision, to tick off progress, or to set up a new project's update, including from another project's repository.
---

# Progress updates

The update is a fixed picture of the agreed plan that gets ticked off week by week. A client reader
opens it to see what is done, what is moving, what each side owes and what they have to decide. It
is useful because it keeps the same shape every week: the same groups, tasks and wording, with ticks
advancing and dates moving only with a recorded reason. Refreshes that rebuilt the structure from
Linear issue titles have dropped agreed items, reordered stages and reworded things, so the plan
belongs to the team and a refresh only works out where it stands.

**The folder.** Each project keeps its data in its own repository, in `docs/progress/` unless its
`CLAUDE.md` names another folder. [../../docs/data-contract.md](../../docs/data-contract.md) defines
every file. Read it before the first step of any run.

**The command.** Two levels above this skill's folder is the plugin's root; `<app>` below is the
`app` folder inside it. Run every step from the project's repository:

```
uv run --project <app> progress-updates <step> docs/progress
```

| Step | Does |
| --- | --- |
| `check` | Checks every file against the data contract and lists every problem |
| `start --as-of <date>` | Begins this week's draft from the last published update |
| `tick docs/progress <states.json>` | Records this week's Linear state for every issue the plan names (the states file goes after the folder) |
| `moved` | Prints what moved since the last published update |
| `build --out <folder>` | Writes the client page once an update is published, and the internal page; lists anything that stopped a page |
| `publish` | Freezes the draft as this week's published update |

Edit `project.json`, `plan.json`, `decisions.csv` and `updates/draft.json` directly; run `check`
after every edit. Never edit a file in `updates/published/`.

## Route the request

- **Set up a project, or rebuild its plan:** Setup.
- **Prepare, refresh or revise this week's update:** Weekly update.
- **Record or change a client decision:** Decisions.
- **Approve or publish:** Publish. Do not refresh first.
- **Present to the client:** `build`, then open the client page. The internal page shows drafts and
  Linear links, so it is for the team only. Nothing is read or changed.
- **Open for the team:** `build`, then open the internal page.
- **Change Linear:** only the exact change the user gave, or one they confirmed in the grilling.

Load the `grilling` skill (from the mattpocock-skills plugin) for Setup and for every weekly
update. Ask everything in one numbered round, each question with a recommended answer, after all
the reading is finished.

## Setup

1. **Find the sources of the agreed plan:** the engagement letter, the latest steering committee
   deck, the project's Linear milestones and their target dates, and the project's `CLAUDE.md` for
   the client's names and terms.
2. **Write `project.json`.** The start date is the kick-off; the end date is handover.
3. **Propose the plan** in one grilling round, then save `plan.json` once it is approved.
   - **Groups and tasks** follow the plan the client was shown, in its order and wording, with its
     dates. A date agreed only roughly ("mid-March") gets a `when` and the date it stands for.
     Each group and task can carry a one-sentence `summary` of what it achieves, shown under its
     name on the page.
   - **Sub-tasks** are what each task is made of, named for a client reader. Linear issues are
     grouped by subject; a sub-task is one subject under its client-facing name, never an issue
     title. Map each sub-task to the issues that prove it. Work with no issues yet gets an override
     ("Planned; not yet in Linear") in the first update.
   - **Milestones** are the releases, stage gates and handover.
   - **Decision owners:** who the client says owns each kind of decision, and who they consult
     (see Decisions).
   - **Deliverables** are what each side hands over, with due dates. Anything the client supplies,
     builds, approves or sends is a client deliverable with its owner, never a task in the plan.
     Each deliverable's owner is the person or people who will hand it over, by name where known.
4. **Run the first weekly update** and publish it once approved. It is the baseline: later updates
   are compared with it, and the page's earlier updates start from it.

## Weekly update

1. **Start** the draft with `start --as-of <steering committee date>`. It carries the last update's
   blockers, risks, questions and overrides forward for the grilling to confirm or clear. If a draft
   already exists, carry on with it: read the sources again and re-run `tick`.
2. **Read the sources** as [references/sources.md](references/sources.md) describes: every Linear
   issue the plan names, the main branch since the last update, and the meetings since the last
   update. Read everything before asking anything.
3. **Tick.** Write `{issue: state type}` for every issue the plan names to a file outside the folder
   and run `tick`. It refuses a plan issue with no state: fetch that issue rather than guess. It
   names any override whose issues have moved, for the grilling.
4. **Run `moved`** to see what has changed since the last published update.
5. **Grill**, in one round. Preparing an update must take no longer than it did with the old tool,
   so ask what it asked: the ticks, statuses held by hand, the headline and changes, blockers,
   decisions and questions. Owners, dates, what a blocker holds up, what a question unlocks: propose
   them from the sources for a yes or no, and leave them out when nobody knows. Only the summary
   and side of a blocker, and the words of a question, are required. Owners of decisions and
   deliverables are the exception: name the person wherever the sources or the user can (see
   Decisions), and ask for each one `check` lists as only an organisation.
   - **Ticks to confirm.** A sub-task whose issues disagree with each other or with its name, an
     override `tick` named, an item whose issues are all cancelled, a Linear state that looks stale.
   - **What moved outside Linear,** from the code and the meetings: access granted, approvals, work
     the client finished or started. Each becomes an override with a dated reason, or a Linear
     change if the user says so.
   - **Plan changes, proposed and never applied silently:** a new, renamed, split or removed item;
     open issues that map to nothing; a date that has to move. A moved task date always needs its
     reason.
   - **Client decisions heard in meetings,** as proposed decision record rows (see Decisions),
     each with its owner and who decided. Ask about any decision made by someone other than its
     owner, and any request to undo something already decided.
   - **Blockers raised or cleared.** When the team is waiting on the client, record it once, as a
     client blocker, naming the client deliverable it waits for, what it holds up and since when
     where the sources say.
   - **Risks and questions** to add or close.
   - **The headline and up to three changes,** with your proposed wording, and how the user wants to
     present it.
6. **Apply only what the user confirmed.** A moved task gets a `changes` entry holding its old dates
   and the reason before its dates change; `check` refuses a moved task without one. Run `check`
   until it passes.
7. **Build and look.** `build`, open the internal page, and read it top to bottom: the headline,
   each stage card against the plan, what the client is asked for, the timeline, the decisions. Report what ticked,
   what moved and why, each override held, and anything left open. Give the page's path.

Everything except Linear IDs and links and the reasons for hand-set statuses reaches the client page,
so write every other field for the client to read.

Use plain UK English a senior client reader can follow, with names where the person owns the action,
as the team presents them. Keep the client's own terms from the project's `CLAUDE.md`.

## Decisions

The decision record is `docs/progress/decisions.csv`: one row per decision the client makes or
needs to make, in the columns the data contract lists. Decisions are proposed from meetings and
confirmed by the user before a row is written. A decided row records who decided, when, and where it
was agreed. A row is never deleted. To reverse a decision, mark its row `reopened` (it keeps what was
decided) and add a new `open` row that names it in `supersedes`; decide that new row when the client
does. A decision no longer needed is `withdrawn`. The page's decision record and the timeline's
decision markers read this file.

The record is how the client is held to its decisions, so keep it exact:

- **Only the client's decisions.** The record exists so a decision has one person at the client
  to point to, and a later reversal by someone else there shows as a change with its cost. A
  decision the team makes itself is not a row here, even when it is labelled a decision in Linear:
  it belongs in the project's own design records. When the sources show the team deciding ("agree
  the design with the tech lead"), ask whether the client must decide anything, and record only that.
- **One owner per decision,** the named person or people at the client who make it and are held
  to it, so the client knows whom to ask without a round of finding out. Take the name from the issue or meeting that raised the decision ("agree
  the design with Sam", "the head of product decides"), then from the who-decides table, and ask
  only when neither says. When nobody knows yet, the organisation will do: `check` lists every
  owner given only as an organisation, and the next grilling asks for the name.
  Record who else was consulted. If someone other than the owner decided, record who actually
  did: the page flags it.
- **A reversal is a change.** Record who asked for it and when, and the extra work it caused in
  days (`rework_days`), estimated with the person who built the work being undone. Leave it empty
  until it is estimated, and ask for the estimate in the next grilling. Never record money.
- **Agree the owners early.** At setup, ask who owns each kind of decision (screen designs, data
  and privacy, contact rules, sign-off of each release, and so on) and who they consult, and write
  them into `plan.json` as `decision_owners`. Ask again whenever a decision of a new kind comes up.
  Each row's `decision_owner` then comes from that table, and its `reopen_if` from what the client
  agreed counts as a late change.

## Publish

Only after the user approves the draft they have seen:

1. `publish`, then `build`. Report the publication ID.
2. Put the pages online as [references/publishing.md](references/publishing.md) describes: the
   internal page for the team, then the client page where the client reads it. Anything sent to the
   client goes only on the user's go.
3. Commit the folder in the project's repository on a branch, following the repository's own rules.
   Never push without the user's go.
