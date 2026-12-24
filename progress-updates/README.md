# progress-updates

A project's steering committee update, kept as data in the project's own repository and built into
pages: one for the client, a summary-only one, and one for the team. Before each steering committee, someone asks
the agent for the update. It reads Linear, the project's main branch and the meetings since the
last update, works out where the agreed plan stands, grills the person running it on anything
unclear and on how to present it, then builds the pages. Publishing freezes that week's update, so
the next one can show what moved.

It replaces the local Progress Updates app, which ran on one laptop and showed one screen. The
skill's core is unchanged: the team owns the plan's shape and wording, and a refresh only ticks it.

## The page

One link for the whole project. It opens on where things stand now, and holds every week before.

| Tab | Shows |
| --- | --- |
| Summary | The headline, the team's verdict when it gives one, the week, stages complete, the next milestone and decisions needed; a row per phase; what changed since the last update; what comes next, beside what we need from the client in a calm blue |
| Timeline | A Gantt chart by week: milestones, the dates decisions and deliverables are due (one mark per date, with a count), key dates, leave with any clash flagged, then each phase and its stages, with a today line and the original dates where a stage has moved. "Show phases only" folds the stages. The key dates are listed in full under it |
| Plan | Every stage as a card tinted by its state (green complete, amber in progress, red blocked, grey not started), with its steps ticked. Every card starts open; "Show stages only" folds them all. Then what each side hands over |
| Decisions and actions | What else the client owes, then the client decision register: open decisions by the date they are due, each with who decides, what it holds up, the options and our recommendation; then what was decided, why, by whom (flagged when outside the agreed deciders), where, and whether it is built. Filters by who decides and by what it holds up |
| Risks | Our own blockers, then the risks and what we are doing about them. Left out when there are none |
| History | How much of the plan was complete each week, what moved in each update, and stages whose dates have moved, with the reason. Any past update opens in the same page as it stood; so does the date picker at the top |

**Export as PDF** saves the summary on one side of A4 (an ordinary week fits), or the whole update,
whatever is filtered or folded on screen. A frame that blocks printing,
such as Unity OS's, says to open the page full screen first.

Every status is written in words as well as its colour.

- The **client** page shows the latest published update. Issue IDs, Linear links and the reasons a
  status was set by hand are left out of the page and its data.
- The **summary** page is the client page's Summary tab on its own, for a reader who should have only
  that. Nothing else is in its data.
- The **internal** page shows this week's draft, links every step to its Linear issues, and says why
  any status was set by hand.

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
<id>-client.html, <id>-summary.html, <id>-internal.html → Folio → Unity OS (client portal)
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
