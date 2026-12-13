---
name: task-prioritisation
description: Build the task prioritisation table, one local page of every open tracker issue and every issue completed in the last week. Use when the user asks for the table, says their review on it is done, is about to prioritise or triage, or wants a weekly roundup of who is working on what.
---

# Task prioritisation

In the **team review** the team walks the table: every open issue and every issue completed in the last seven days, status reading Open, In progress or Complete and priority High, Medium or Low, each red, amber or green. The user edits priority, owner and the queue on the page and presses Save changes, which downloads one changes file, and **apply** writes it to the tracker.

The project declares its tracker in `docs/agents/task-prioritisation.json`. When that file does not exist, read [CONFIG-FORMAT.md](CONFIG-FORMAT.md), propose the file to the user from what the tracker holds, and write it once they agree. The scripts need a Python with `python-dotenv`, and run from the project root with `LINEAR_API_KEY` in the project's `.env`. A client's feedback sheet and the issues raised from it belong to `/uat-tracker`, which also sets the rule that during UAT only its issues are built.

## Refresh and apply

1. **Fetch every issue.** For a Linear project, run `python <this skill>/scripts/fetch_issues.py docs/agents/task-prioritisation.json`. It takes every issue of the config's `linear_project`, open or closed, and writes `issues.json` to `output_dir`. Another tracker needs its own fetch writing the same file: one JSON list of `{"id", "title", "status", "status_type", "completed_at", "assignee", "priority", "milestone", "labels"}`, `null` where there is no value, with Linear's status types (`triage`, `backlog`, `unstarted`, `started`, `completed`, `canceled`, `duplicate`). Done when it prints the count.
2. **Build the table.** Run `python <this skill>/scripts/build_table.py docs/agents/task-prioritisation.json <output_dir>/issues.json`. It keeps open issues and those completed in the last seven days, and drops cancelled and duplicate ones. A `KeyError` names a status or priority the config's maps lack: agree its mapping with the user, add it to the config and run again.
3. **Check and open.** Open `index.html` in `output_dir` and report both scripts' counts.
4. **Apply the review.** When the user says the review is done, take the newest `task-prioritisation-changes*.json` in their Downloads folder (ask where it is if it is not there). Each change names an issue by its `id`, the `field` and its `to` value, where an empty string means none.
   - Update each issue through the tracker: `priority` through the config's `tracker_priority`, `owner` as the assignee, and `queue` by adding the queue label for `"Yes"` or removing it for `"No"`.
   - Move the changes file into `output_dir`, so it is never applied twice, then rebuild the table (steps 1 to 3) and report each change applied. Done when every change in the file is reported as applied.

`output_dir` stays out of git: it holds generated copies of the tracker.
