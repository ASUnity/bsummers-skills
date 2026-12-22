# progress-updates

A project's steering committee update, kept as data in the project's own repository and built into
two pages: one for the team and one for the client. Before each steering committee, someone asks
the agent for the update. It reads Linear, the project's main branch and the meetings since the
last update, works out where the agreed plan stands, grills the person running it on anything
unclear and on how to present it, then builds the pages. Publishing freezes that week's update, so
the next one can show what moved.

It replaces the local Progress Updates app, which ran on one laptop and showed one screen. The
skill's core is unchanged: the team owns the plan's shape and wording, and a refresh only ticks it.

## The page

Two pages, as tabs, each talked through top to bottom: **Delivery** (the top, timeline, plan and what the client owes, with deliverables and earlier updates under the plan) and **Decisions** (the decision record). The layout fits the frame Unity OS shows it in: three stage cards a row there, four on a full screen.

| Part | Shows |
| --- | --- |
| Top | The headline, the week, how many stages are complete, the next milestone, one tile per phase with a bar per stage, and what changed since the last update |
| Timeline | A Gantt chart by week: milestones, then what matters to the client (each key date's delivery and review, with the date first agreed when it has moved, the dates decisions are due, and everyone's leave, with any clash flagged), then each stage, with a today line and the original dates where a stage has moved |
| Delivery plan | Every stage as a card tinted by its state (green complete, amber in progress, red blocked, grey not started), with its steps ticked. Every card starts open; one click folds a card, and "Fold finished stages" folds the finished ones |
| Beside the plan | What we need from the client, where the old app had it, in a calm blue rather than red: blockers on their side and what each unlocks, reviews due, their own work (finished items fold into one line), decisions needed and questions. It moves down the page with the reader; on a phone it follows the plan |
| Decision record | Read from the client decision register: open decisions, those due in the next two weeks, decided and reversals, then each decision with its question, options, recommendation, who decides, decide-by date and the milestone it holds up, or once decided what was chosen, why, who actually decided (flagged when outside the agreed deciders), where it was agreed, whether it is built, and its history. Filters by who decides and by milestone; settled decisions fold into one line |
| At the end | Our own blockers and the risks, then deliverables (a side with none is left out; finished ones fold into one line), and earlier updates with what moved each week and how dates have moved. Each sits in its own box, open, and folds with one click |

Every status is written in words as well as its colour. The page prints or saves as a PDF as it
stands on screen (A4 landscape), so what is folded stays out: fold or open a stage or section first.

The **internal** page shows this week's draft, links every step to its Linear issues, and says why
any status was set by hand. The **client** page shows the latest published update only; issue IDs,
Linear links and those reasons are left out of the page and its data.

## How it works

```text
project repository
└── docs/progress/            plan.json, updates/   (the data contract; decisions and key dates are read from docs/cdr/)
        │
        │  the skill: read Linear, main and meetings → tick → grill → write
        ▼
progress-updates check │ start │ records │ tick │ moved │ build │ publish        (app/, Python)
        │
        ▼
<id>-internal.html, <id>-client.html → Folio → Unity OS (client portal)
```

- [`docs/data-contract.md`](docs/data-contract.md) defines every file and how each status is
  worked out.
- [`skills/progress-updates/SKILL.md`](skills/progress-updates/SKILL.md) is what the agent follows.
- [`docs/decisions.md`](docs/decisions.md) records why it is built this way.

## Install on a machine

[uv](https://docs.astral.sh/uv/) and Python 3.13; the app has no dependencies, and `uv` makes its
environment on first use. `build` also needs Unity's brand fonts, from the Unity Credentials plugin. The skill also uses the Linear, Microsoft 365, Notion and Unity
Folio connectors where they are signed in.

## Development

From `app/`:

```
uv run python -m unittest discover -s tests
uv tool run ruff check progress_updates tests
uv tool run ty check progress_updates tests
```

The tests use a made-up project (`tests/fixture.py`) and need no network. Check a change to the page
in a browser at 1366×768, 1920×1080 and 390 wide, in both pages, with every stage open, and in
the printed PDF.
