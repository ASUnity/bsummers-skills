---
name: design-decision
description: "Record a decision below the ADR bar as a DDR (design decision record), one row in the project's decision register, before it is built. Use when a choice between approaches is settled in conversation, in any grilling or in a review round, or the user says \"record that\", \"DDR\" or \"add it to the register\"."
---

# Design decision

A design decision is a choice where **there were several ways to approach something and the project is
locking one**: how something acts, a coding style, a package. "The section heading pins level with its
sibling heading", "prompt construction never makes calls", "retries use the stdlib, not a library".
Losing one means the production build quietly differs from what was agreed. So each becomes a row in
the project's **design decision register**, a CSV. A row is a DDR, a design decision record, with a
`D99` identifier. If there was only one sensible way, there is no decision to record.

> **An ADR records what the product is and why, or a choice you would pay to undo. A DDR records how
> something is built: a rule you would just change.**

Ask two questions, in this order, before writing a row:

1. **Is it about the product as a whole: its purpose, who it is for, what it stands for, a concept
   everything else rests on?** Then it is an ADR, however cheaply its words could change. "The product
   exists to get small shops paid on time" is an ADR. "A customer can pay from the email alone" is a
   rule for building one part, so it is a row.
2. **Would you pay to undo it?** Then it is an ADR.

Only a decision that answers no to both is a DDR: a rule for how one part is built or behaves. Breadth
is not the test. A narrow choice can be irreversible and wants an ADR; a decision as wide as a whole
visual language can be reversed in an afternoon and wants a row.

The register is a CSV because its value is in being filtered: every unbuilt `must`, every `high` risk
row, everything in one area, in one sort. Accepted rules apply to both prototype and production unless
explicitly limited. A built experiment or passing test is not acceptance of a rule.

The columns, tags and weights live in [DDR-FORMAT.md](../domain-modeling/DDR-FORMAT.md), and the
area list in [taxonomy.json](../domain-modeling/taxonomy.json). Read both before writing a row.

## Project declaration

The skill is the method; the project supplies the places, and they are fixed defaults, as the ADR
folder is:

- the **register**, `docs/ddr/register.csv`, with its `project_taxonomy.json` beside it;
- the **glossary**, `GLOSSARY.md`;
- the **ADR folder**, `docs/adr/`;
- the **tracker** and its conventions, in `docs/agents/issue-tracker.md`;
- the **values file**, the project's design rulebook (such as `DESIGN.md`), when it has one, named in
  `docs/agents/domain.md`.

Where a project keeps a record somewhere else, `docs/agents/domain.md` says so. These places are never
named in `CLAUDE.md` or `AGENTS.md`, whose `## Agent skills` block only points at `docs/agents/`.

If the project has no register or no tracker set up, ask the user before writing anything
(`setup-matt-pocock-skills` sets both up). Do not create a register without their go.

## Companion skills

- **Explicit invocation:** when the user invokes this skill by name, call the Skill tool twice,
  for "grilling" and "domain-modeling", before recording decisions. Loading them does not require asking questions whose
  answers are already established.
- **Automatic invocation:** normally load both companions too. They may be skipped only when the
  context unambiguously supplies every column of the row with no unresolved choice or terminology
  conflict.

## Decision status

| Status | Meaning |
|---|---|
| `proposed` | A suggestion or option awaiting the user's decision; not a build instruction |
| `in-research` | The user has agreed the point matters but a fact must be found first; a named tracker issue owns the investigation and the row becomes `proposed` or `accepted` when it closes |
| `accepted` | The user has agreed the rule; it may still be unimplemented, blocked or untested |
| `rejected` | The user declined it; retain the reason so it is not proposed again without new evidence |
| `deferred` | The user explicitly postponed the decision, not merely its implementation |

Promote a proposal only on explicit acceptance, recording who accepted it and when. Preserve its id.
Implementation, silence, a meeting suggestion or a recommendation inside an issue cannot promote it.

## 1. Route it

Decide where the thing belongs before writing anything. One place per thing; the others only point.

| It is | Home |
|---|---|
| A decision on how a part is built or behaves: several approaches, one locked | A row in the register |
| A decision about the product as a whole (its purpose, its audience, a founding concept), or one you would pay to undo | An ADR in `docs/adr/`, via `domain-modeling`, with its tags in the front matter and no row |
| A term | The glossary, via `domain-modeling` |
| A change to the design rulebook | The values file, and only when the user has set out to change that rulebook |
| An action, an experiment, a verification, a question for someone | The tracker |
| A pointer from code | Nothing: code comments never cite a DDR, an ADR or a tracker issue |

A value that realises a decision (16px, a hex colour, 0.7s) lives in the code and, where the value is
the decision, in the row's `statement`. It does not go in the values file unless the user is changing
the rulebook. A decision needing a page of argument has failed the reversibility test: it is an ADR,
not a long row. Experiments, dated actions and measurement notes never go in a record; they go in the
tracker.

## 2. Gather the row's parts

Use the conversation and dated source records, not inferred intent from code. Capture unresolved
options as `proposed` rather than losing them or choosing for the user. Never invent a reason or a
source to fill a cell.

- **`status`**, with prototype-only, production-only or provisional limits stated in the `statement`.
- **`layer`**, **`area`**, **`sub_area`** and **`project_taxonomy`**: where the code lives, what kind of
  decision it is (from `taxonomy.json`, using its boundary examples when two seem to fit) and which of
  the project's parts it touches (from `project_taxonomy.json`, several allowed, empty when none in
  particular). A value outside the lists means ask, not invent. If the project taxonomy seems to be
  missing a part, propose the addition to the user rather than stretching an existing one.
- **`priority`** and **`risk`**. Priority is how vital the feature is; risk is the cost of building it
  wrong and sets how much care implementation gets. Weigh them separately.
- **`built_prototype`** and **`built_production`**, each `yes`, `partial` or `no`. A new row is
  normally `no` and `no`. After the implementing edit, flip that surface to `partial` in the same change.
  `yes` is the user's alone, with "signed off <surface>
  <date>" added to `why`.
- **`decided`**, the date in ISO form.
- **`statement`**, the rule in one or two plain present-tense sentences. One rule per row: past about
  600 characters it is several rules and wants splitting.
- **`why`**, the observation or trade-off that produced it, in one or two sentences. A rule hiding in
  `why` belongs in the `statement` or its own row.
- **`alternatives`**, required: the other approaches seriously considered and why each lost. If there
  were none, it is not a DDR.
- **`tracker_issue`**, where the discussion happened, by identifier.
- **`settled_by`**, for every `proposed`, `in-research` or `deferred` row: the tracker issue that will
  settle it. If none exists one is created (step 5) before the row is written.
- **`supersedes`** and **`adrs`**, ids only. Leave **`superseded_by`** empty.

## 3. Check the register first

Filter the register for the nouns in the rule and for its area and project part. Three outcomes:

- **Already recorded**: say so, cite the id, write nothing.
- **Accepted replacement conflicts with a row**: write the new row and delete the old one, as
  DDR-FORMAT.md's "Supersession" says. A proposal does not replace an accepted rule.
- **New**: write it.

Also check the project's `CLAUDE.md` and ADR folder. Flag an unresolved conflict with those to the
user rather than silently changing them.

## 4. Number and write

Read the register immediately before writing; preserve newer decisions from other sessions. The next
number is the highest existing id plus one. Append the row at the end of the file, columns in the
order given in DDR-FORMAT.md, **every field double-quoted**.

A proposed row names its proposer and proposal date. Record acceptance or rejection with its date when
it happens. The records check runs from the sync hook when the turn ends and stops a bad row
reaching `main`; fix what it names and the check runs again at the end of the turn.

Write the row **before** the edit that implements it: the user steers the record, not just the code.
Keep the row's wording the same as the tracker comment, so one search finds both. The code carries
no id: code comments never cite a DDR, an ADR or a tracker issue.

## 5. The tracker

- Offer a one-line tracker comment on the issue citing the id ("Recorded as D107: …"). Writing to the
  tracker is an external step: state what will be posted and wait for the user's go unless they have
  already asked for the tracker update in this conversation.
- For a `proposed`, `in-research` or `deferred` row with no settling issue, search the project's issues
  first and reuse an open issue whose done-when covers the point. Otherwise draft one: title, the open
  question, the options with the recommendation and its date, the id, and a done-when that names the
  decision. Show the draft and wait for the user's go. The link runs both ways: `settled_by` carries the
  identifier and the issue body names the DDR ("Register: D132").

## 6. Report

Report the id(s) with each described in plain words, its status, tags, priority and risk, and what it
replaced. Never report a row by its id alone.

**Example**

Conversation: the user rejects the fade beneath a pinned section heading and asks for the heading to
be solid from the header's edge so released cards are never seen again.

Row written (line wrapped here; it is one line in the file):

```csv
"D99","accepted","frontend","presentation","layout","checkout","should","medium","partial","no",
"2026-03-16","The pinned section heading sits at the header's bottom edge, level with its sibling
heading, with a solid background from the header to the docked card top; a released card passes
behind it and is not seen again.","Cards had reappeared above the label through a 16px gap.","D62 put a
fade beneath the heading; dropped because it fogged the cards.","ENG-134","","D62","",""
```

Report: "D99, the pinned section heading sits solid at the header's edge: accepted, presentation /
layout, checkout, should / medium, built partial in the prototype; replaces D62, the earlier fade, now deleted."

## What this skill does not do

It does not make the decision. Record options as `proposed`, then use `grilling` beside
`domain-modeling` when the user wants to settle them. It does not write ADRs or glossary entries
itself, or turn a prototype into a production-readiness claim.
