# progress-updates

A project's steering committee update, kept as data in the project's own repository and built into
two pages: one for the team and one for the client. Before each steering committee, someone asks
the agent for the update. It reads Linear, the project's main branch and the meetings since the
last update, works out where the agreed plan stands, grills the person running it on anything
unclear and on how to present it, then builds the pages. Publishing freezes that week's update, so
the next one can show what moved.

It replaces the local Progress Updates app, which ran on one laptop and showed one screen. The
skill's core is unchanged: the team owns the plan's shape and wording, and a refresh only ticks it.

## The pages

| Tab | Shows |
| --- | --- |
| Overview | The headline, what changed since the last update, work under way, the next four weeks, what the client needs to do, decisions they need to make |
| Plan | The plan as a Gantt chart by week: tasks grouped as the client was shown them, each task's client-facing steps, milestones, both sides' deliverables and decision dates, a today line, and the original dates where a task has moved |
| Deliverables | What each side hands over, when, and its status; a client deliverable the team is waiting on says what it holds up and for how long |
| Decisions | The client's decision record: open decisions with their options and deadline, and decisions made, with who made them, when, where, and what would reopen them |
| Blockers and risks | What the team is waiting on the client for, other blockers, risks and open questions |
| History | Every published update with what moved that week, and each task's original dates against its current ones |

Every status is written in words beside its colour. The page can be presented (full screen, arrow
keys move between tabs) and printed or saved as a PDF (every tab in turn, A4 landscape).

The **internal** page shows this week's draft, links every step to its Linear issues, and says why
any status was set by hand. The **client** page shows the latest published update only; issue IDs,
Linear links and those reasons are left out of the page and its data.

## How it works

```text
project repository
└── docs/progress/            plan.json, decisions.csv, updates/   (the data contract)
        │
        │  the skill: read Linear, main and meetings → tick → grill → write
        ▼
progress-updates check │ start │ tick │ moved │ build │ publish        (app/, Python)
        │
        ▼
<id>-internal.html, <id>-client.html → Folio → Unity OS (client portal)
```

- [`docs/data-contract.md`](docs/data-contract.md) defines every file and how each status is
  worked out.
- [`skills/progress-updates/SKILL.md`](skills/progress-updates/SKILL.md) is what the agent follows.
- [`docs/decisions.md`](docs/decisions.md) records why it is built this way.

## Install on a machine

Nothing beyond [uv](https://docs.astral.sh/uv/) and Python 3.13. The app has no dependencies; `uv`
makes its environment on first use. The skill also uses the Linear, Microsoft 365, Notion and Unity
Folio connectors where they are signed in.

## Development

From `app/`:

```
uv run python -m unittest discover -s tests
uv tool run ruff check progress_updates tests
uv tool run ty check progress_updates tests
```

The tests use a made-up project (`tests/fixture.py`) and need no network. Check a change to the page
in a browser at 1366×768, 1920×1080 and 390 wide, in both pages, with every task's steps open, in
presenting mode and in the printed PDF.
