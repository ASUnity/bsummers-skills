---
name: progress-updates
description: Prepare, refresh, approve or present a project's steering committee update, a presentation in five steps (summary, Gantt timeline, progress with the plan's stages ticked off, risks, and what the client must decide and do, from the project's CDR register) with every past week saved whole, built as a client page, a one-screen brief and an internal page, with PDFs. Use whenever someone asks for a project update, a steerco or steering committee update, a weekly update, a progress page, a client status view or a delivery briefing, to tick off progress, or to set up a new project's update, including from another project's repository.
---

# Progress updates

The update is a fixed picture of the agreed plan that gets ticked off week by week. A client reader
opens it to see what is done, what is moving, what each side owes and what they have to decide. It
is useful because it keeps the same shape every week: the same groups, tasks and wording, with ticks
advancing and dates moving only with a recorded reason. Refreshes that rebuilt the structure from
Linear issue titles have dropped agreed items, reordered stages and reworded things, so the plan
belongs to the team and a refresh only works out where it stands.

**Any project, any team.** Nothing here is about one project. Each project has one small folder of its own,
which Setup writes with the user the first time; nobody fills in a template by hand.

**The folder.** Each project keeps its data in its own repository, in `docs/progress/` unless its
`CLAUDE.md` names another folder. [../../docs/data-contract.md](../../docs/data-contract.md) defines
every file. Read it before the first step of any run.

**The command.** Two levels above this skill's folder is the plugin's root; `<app>` below is the
`app` folder inside it. Run every step from the project's repository:

```
uv run --project <app> progress-updates <step and its arguments, as in the table>
```

| Step, as written after `progress-updates` | Does |
| --- | --- |
| `check docs/progress` | Checks every file against the data contract and lists every problem |
| `start docs/progress --as-of <date>` | Begins this week's draft from the last published update |
| `tick docs/progress <states.json>` | Records this week's Linear state for every issue the plan names, and prints notes for the grilling |
| `records docs/progress [--cdr F \| --no-cdr] [--key-dates F \| --no-key-dates] [--ddr F \| --no-ddr]` | Reads the client decision, key dates and DDR registers and keeps a copy in the draft; it never writes them |
| `moved docs/progress` | Prints what moved since the last published update |
| `build docs/progress --fonts <brand fonts> --out <folder> [--preview] [--pdf]` | Writes the client page and the brief once an update is published, and the internal page; lists anything that stopped a page. `--preview` writes the client's two pages as the draft would publish them, and publishes nothing. `--pdf` also saves the client's pages as PDFs, using the machine's Chrome or Edge |
| `publish docs/progress` | Freezes the draft as this week's published update |

`build` needs Unity's brand fonts, which are licensed and so never kept in this repo: pass the `brand/assets/fonts` folder of the Unity Credentials plugin's `marketing-materials` skill. A synced plugin keeps it at `~/.claude/plugins/synced/<id>/unity-credentials/skills/marketing-materials/brand/assets/fonts`, so find it with a search for `unity-credentials/skills/marketing-materials/brand/assets/fonts` under `~/.claude/plugins/`. If it is not installed, ask the user to install that plugin.

Edit `project.json`, `plan.json` and `updates/draft.json` directly; run `check`
after every edit. Never edit a file in `updates/published/`.

## Route the request

- **Set up a project, or rebuild its plan:** Setup.
- **Prepare, refresh or revise this week's update:** Weekly update.
- **Record or change a client decision:** not this skill. The `design-decision` skill writes CDRs;
  this one only reads them (see Client decisions and key dates).
- **Approve or publish:** Publish. Do not refresh first.
- **Present to the client:** `build`, then open the client page. The internal page shows drafts and
  Linear links, so it is for the team only. Nothing is read or changed.
- **Give someone the one-page plan.** Use the brief. Check all phase boxes, stage names, statuses,
  counts and the short client list at 1440 × 900 and 1140 × 700, then open a stage, a phase and every step.
  The details should scroll without changing the text size or column positions. Check the
  `--pdf` output fits one landscape A4 page. If the recipient should only see the overview, use the
  brief PDF with steps closed. The separate HTML includes step names even when collapsed.
- **See an earlier week:** this week's client or internal page. **Past updates** in its header opens
  every week's presentation as it was given, so an old page is never rebuilt or sent again.
- **Open for the team:** `build`, then open the internal page.
- **Change Linear:** only the exact change the user gave, or one they confirmed in the grilling.

Load the `grilling` skill (from the mattpocock-skills plugin) for Setup and for every weekly
update; if it is not installed, carry on without it. Ask everything in one numbered round, each question with a
recommended answer, after all the reading is finished: one round here, even though that skill allows more.

**On a machine's first run,** check what is there and say in one short list what is missing and what it costs:
`uv` and the brand fonts are needed; Google Chrome or Edge only for PDFs; the connectors (Linear, Microsoft 365,
Notion, Folio) only for the sources and the upload that use them.

## Setup

1. **Find the sources of the agreed plan:** the engagement letter, the latest steering committee
   deck, the project's tracker milestones and their target dates, and the project's `CLAUDE.md` for
   the client's names and terms. Then ask the user for whatever is not written down; that can be all of it.
2. **Write `project.json`.** The start date is the kick-off; the end date is handover. Leave out the two
   Linear addresses when the project is not tracked there.
   **Write `sources.md`** beside it by going through this list with the user, so that nothing is forgotten: the
   tracker (Linear, Jira, Planner), the code (GitHub, Azure DevOps), the decision registers, meetings (Teams, Notion),
   client emails (Outlook), team chats and channels (Teams, Slack), chats no connector reaches (WhatsApp), and documents (SharePoint,
   OneDrive, Notion). One line each, with the exact project, channel, people or folder to read, "ask" where only the
   user can look, and "none" where there is none. No secrets. If the client can read this repository, they can read this file too, so
   describe an internal chat plainly or put "ask". Every weekly run reads what it names and nothing else.
3. **Propose the plan** in one grilling round, then save `plan.json` once it is approved.
   - **Groups and tasks** follow the plan the client was shown, in its order and wording, with its
     dates. A date agreed only roughly ("mid-March") gets a `when` and the date it stands for.
     Each group and task can carry a one-sentence `summary` of what it achieves, shown under its
     name on the page.
   - **Sub-tasks** are what each task is made of, named for a client reader. Linear issues are
     grouped by subject; a sub-task is one subject under its client-facing name, never an issue
     title. Map each sub-task to the issues that prove it. Work with no issues yet gets an override
     ("Planned; not yet in Linear") in the first update. A project with no Linear gives every sub-task and
     deliverable an empty `issues` list and an override.
   - **Milestones** are the releases, stage gates and handover.
   - **Deliverables** are what each side hands over, with due dates. Anything the client supplies,
     builds, approves or sends is a client deliverable with its owner, never a task in the plan.
     Each deliverable's owner is the person or people who will hand it over, by name where known.
   - **Client decisions and key dates** are drafted with the delivery plan into the project's CDR and
     key dates registers by the `design-decision` skill, not here.
4. **Run the first weekly update** and publish it once approved. It is the baseline: later updates
   are compared with it, and the page's history starts from it, so settle every start and end date
   first: from then on a date moves only with a reason the client can read.

## Weekly update

1. **Start** the draft with `start --as-of <steering committee date>`. It carries the last update's
   blockers, risks, questions, overrides and current leave forward for the grilling to confirm or clear. If a draft
   already exists, carry on with it: set its `as_of` to the date this update is for, take out leave that has ended, read
   the sources again and re-run `tick`. If last week's update was committed on a branch of its own, merge that branch
   first: two updates started from the same one cannot both be kept.
2. **Read the sources** the project's `sources.md` names, as [references/sources.md](references/sources.md)
   describes: the tracker, the code, and the meetings, emails and chats since the last update. For
   `ask`, get the information from the person running the update in the question round. Skip
   `none`. If the list is missing or ambiguous, ask for the scope before looking outside the
   progress folder. With no source to read, go straight to the grilling.
3. **Read the records.** For the registers in scope, fetch the client decision register (`docs/cdr/register.csv`), the key dates
   register (`docs/cdr/key_dates.csv`) and the DDR register (`docs/ddr/register.csv`) from the
   branch that holds the project's records to files outside the folder, for example
   `git show origin/<branch>:docs/cdr/register.csv > <file>`, and run `records` with them. That is the
   records branch where the project's `CLAUDE.md` names one, else `main`. If neither has `docs/cdr/`,
   ask in the grilling and run `records` once answered, before `check` in step 7.
   A register the project does not have is passed as `--no-cdr`, `--no-key-dates` or `--no-ddr`; with
   no DDR register the internal page says the build is not tracked. `records` refuses a malformed row, and a register that has lost a decision, a key date or a
   date first agreed that an earlier update showed: report either to the user, since only the skill
   that writes the register may fix it. Tell them too about any DDR it says is not in the register.
4. **Tick** (only for a project in Linear; otherwise ask about every step not yet complete in the grilling, grouped by
   stage, and record each answer as an override). Write `{issue: state type}` for every issue the plan names to a file outside the folder
   and run `tick`. It refuses a plan issue with no state: fetch that issue rather than guess. An issue
   Linear cannot find, or shows as trashed, goes in as `deleted`. `tick` prints notes for the
   grilling: deleted issues to remove from the plan, overrides whose issues have moved or now disagree
   with them, and items now ticked from fewer issues because some were cancelled or deleted.
5. **Run `moved`** to see what has changed since the last published update.
6. **Grill**, in one round. Preparing an update must take no longer than it did with the old tool,
   so ask what it asked: the ticks, statuses held by hand, the headline and changes, blockers,
   decisions and questions. Owners, dates, what a blocker holds up, what a question unlocks: propose
   them from the sources for a yes or no, and leave them out when nobody knows. Only the summary
   and side of a blocker, and the words of a question, are required. Owners of deliverables are the
   exception: name the person wherever the sources or the user can, and ask for each one `check`
   lists as only an organisation.
   - **First publication.** Confirm the reporting date, the plan's start and end dates and any
     delivery already shown as early or late. Check the original date was agreed with the client.
     Group open decisions without a named decider by subject and ask who can decide them. If this
     is still unknown, make it clear that the page will ask the client. Refer register corrections
     to the person maintaining the records.
   - **Ticks to confirm.** Every note `tick` printed, a sub-task whose issues disagree with each other
     or with its name, an item whose issues are all cancelled, a Linear state that looks stale.
   - **What moved outside Linear,** from the code and the meetings: access granted, approvals, work
     the client finished or started, work that is built but waiting on a deploy. Each becomes an override with a dated reason, or a Linear
     change if the user says so.
   - **Plan changes, proposed and never applied silently:** a new, renamed, split or removed item;
     open issues that map to nothing; a date that has to move. A moved task date always needs its
     reason.
   - **Client decisions the register lacks,** heard in meetings or seen in the code, and register
     rows that look out of date. Name each for the user to record with the `design-decision` skill;
     this skill never writes the register.
   - **Leave** in the next eight weeks, ours and the client's, and any change to leave already listed.
     It goes in the draft's `leave`, with each person's name, side and dates.
   - **Blockers raised or cleared.** When the team is waiting on the client, record it once, as a
     client blocker, naming the client deliverable it waits for, what it holds up and since when
     where the sources say.
   - **Milestones whose date has come.** Nothing completes a milestone but a hand-set override, and until it has one
     the client sees it as late. Ask whether each was reached, and when.
   - **Risks and questions** to add or close, including any the ticks now contradict (a risk that work
     has not started, when it has).
   - **The headline and up to three changes,** with your proposed wording, and how the user wants to
     present it.
   - **On track, at risk or off track,** with the reason in one sentence, if the team wants to say so.
     It is the team's own verdict, so propose one from what is late, blocked or due and never fill it in
     unasked. It goes in the draft's `health`, is asked afresh each week, and the page shows nothing without it.
7. **Apply only what the user confirmed.** A moved task gets a `changes` entry holding its old dates
   and the reason before its dates change; `check` refuses a moved task without one. When a date moves, look at the stages that
   start or finish around it and ask whether they move too. A milestone or deliverable that moves has no reason of its
   own on the page, so say why in the headline or a change. After any change
   to the plan's issues, run `tick` again with the same states file. Run `check` until it passes, and put everything it lists to confirm to the user: above all, each hand-set
   status nobody has looked at since last week.
8. **Build and look.** `build`, open the internal page, and press Next through every step: the summary, the
   timeline's bars, decisions due, key dates and leave, each stage card against the plan, the risks,
   what the client is asked for and the decisions. Then look at what moved, under Past updates. Then `build --preview` and read the client page
   and the brief, which show what the client will see, marked as a preview so they are not sent by mistake. Check that no words the client will read carry a guest's
   details, such as a name or booking reference, quoted from a source: publishing freezes them. No command can recognise
   a private remark, so list for the user every sentence that is new since the last update, with where each came from
   (the meeting, email, chat or their own answer), and which sources were read and which were not. Report what ticked,
   what moved and why, each override held, and anything left open. Give the page's path.

Everything except Linear IDs and links and the reasons for hand-set statuses reaches the client page,
so write every other field for the client to read.

Keep monetary amounts and internal references out of every client field, including the project name.
Use plain UK English a senior client reader can follow, with names where the person owns the action,
as the team presents them. Keep the client's own terms from the project's `CLAUDE.md`.

## Client decisions and key dates

The page reads two registers the project keeps with its other records, in the formats the
mattpocock-skills plugin defines (`design-decision/CDR-FORMAT.md` and `KEY-DATES-FORMAT.md`):

- **Client decisions (CDRs).** Each decision the client owns, its agreed deciders, its decide-by date
  and the milestone it holds up; once decided, what was chosen, why, who actually decided and where.
  Each replacement counts as a revision on the team page. The client count excludes drafts they
  never saw. Only revisions to decisions already made count under "Changes after agreement".
  A new date for an open question is a revision only. A decision made by anyone outside the agreed deciders
  is flagged. Whether a decision is built comes from the DDRs it led to.
- **Key dates.** What the client will be shown to review and when, with the date first agreed, so
  every slip shows.

This skill never writes either register; the `design-decision` skill does. When the sources show a
decision or a key date the registers lack or have wrong, name it in the grilling for the user to
record there.

## Publish

Only after the user approves the draft they have seen:

1. `publish`, then `build --pdf`. Open the client page and read it before it goes anywhere. Report the
   publication ID.
2. Put the pages online as [references/publishing.md](references/publishing.md) describes, each as a new
   version of the page it already has, so the client keeps one link for the whole project: the
   internal page for the team, then the client page (and the brief, if anyone is to have only that) into Unity OS, through its MCP when it is
   connected and through the portal link otherwise. Before sharing with the client, confirm the service,
   version and audience and get separate approval to share.
3. If the folder is not in a repository, it is the only copy of the project's history: keep it in the team's shared,
   backed-up drive (SharePoint, OneDrive) and say where. If it is in one, commit it on a branch named `progress/<as_of>`, following the
   repository's own rules, once the page IDs are in `project.json`. If the pages do not go online in
   this run, commit without them and again when they do. Never push without the user's go.
