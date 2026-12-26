"""A project's progress folder: reading it, checking it, and the draft and publish steps.

Drafts are edited until they are published. Published updates are written once, with exclusive
creation, and the application never changes or deletes them.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from .history import Snapshot, index, task_changes
from .model import (
    DOUBTFUL_WORDS,
    PUBLISHED_PROJECT,
    SCHEMA_VERSION,
    Check,
    DataError,
    check_cdrs_kept,
    check_client_text,
    check_key_dates_kept,
    check_plan,
    check_project,
    check_update,
    client_words,
    item_issues,
    only_organisation,
    plan_issues,
    publication_id_ok,
    read_json,
    read_records,
)
from .status import IGNORED, issue_status, resolve


class ProgressFolder:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.updates = self.root / "updates"
        self.published = self.updates / "published"
        self.draft_path = self.updates / "draft.json"

    # --- reading ----------------------------------------------------------------------------------

    def project(self) -> dict[str, Any]:
        return read_json(self.root / "project.json", "project.json")

    def plan(self) -> dict[str, Any]:
        return read_json(self.root / "plan.json", "plan.json")

    def draft(self) -> dict[str, Any] | None:
        return read_json(self.draft_path, "updates/draft.json") if self.draft_path.exists() else None

    def publications(self) -> list[tuple[str, dict[str, Any]]]:
        """Published updates, oldest first, as (publication id, update)."""
        if not self.published.exists():
            return []
        found = []
        for path in sorted(self.published.glob("*.json")):
            if not publication_id_ok(path.stem):
                raise DataError([f"updates/published/{path.name}: not a publication file name"])
            found.append((path.stem, read_json(path, f"updates/published/{path.name}")))
        return found

    # --- checking ---------------------------------------------------------------------------------

    def unnamed_owners(self) -> list[str]:
        """Owners given only as an organisation, for the next grilling to put a name to.
        Allowed, since the person may not be known yet; run after a passing check."""
        client = self.project()["client"]
        found = [f"plan.json deliverable {d['id']}.owner: {d['owner']}"
                 for d in self.plan()["deliverables"] if d.get("owner") and only_organisation(d["owner"], client)]
        publications = self.publications()
        latest, where = (self.draft(), "updates/draft.json") if self.draft() is not None else (
            (publications[-1][1], f"updates/published/{publications[-1][0]}.json") if publications else (None, ""))
        if latest is not None:
            found += [f"{where} {kind} {item['id']}.{key}: {item[key]}"
                      for kind, key in (("blockers", "owner"), ("questions", "answer_owner"))
                      for item in latest[kind] if item.get(key) and only_organisation(item[key], client)]
        return found

    def to_confirm(self, today: date) -> list[str]:
        """What only a person can settle before this draft goes to a client; run after a passing check.

        A status set by hand is carried forward each week, so one nobody has looked at again reads as news.
        """
        draft, plan, publications = self.draft(), self.plan(), self.publications()
        if draft is None:
            return []
        items, before = index(plan), publications[-1][1]["overrides"] if publications else {}
        as_of = date.fromisoformat(draft["as_of"])
        notes = []
        if (today - as_of).days > 6:
            notes.append(f"This update is dated {as_of}, {(today - as_of).days} days ago: is that still the date it is for? "
                         "If not, correct as_of and read the sources again")
        # Nothing completes a milestone but the team saying so, and one left alone reads as late.
        notes += [f"{m['name']}: reached? It was due on {m['date']}, and the client sees it as late until it is set complete by hand"
                  for m in plan["milestones"]
                  if date.fromisoformat(m["date"]) <= as_of and draft["overrides"].get(m["id"], {}).get("status") != "completed"]
        if publications:
            notes += _moved_without_reason(publications[-1][1]["plan"], plan)
        records = draft["records"]
        prior_dates = publications[-1][1]["records"]["key_dates"] if publications else []
        previous = {row["id"]: row["deliver_on"] for row in prior_dates}
        for row in records["key_dates"]:
            old = previous.get(row["id"])
            current = row["deliver_on"]
            if old and old != current:
                notes.append(f"{row['deliverable']}: last time we said {old}, now {current}. Does the update say why?")
            elif not old and current != row["planned_on"]:
                notes.append(f"{row['deliverable']}: was {row['planned_on']} agreed with the client? "
                             f"The page compares delivery on {current} to that date.")
        missing = [row["id"] for row in records["cdrs"] if row["status"] == "open" and not json.loads(row["deciders"])]
        if missing:
            notes.append(f"Who decides {', '.join(missing)}? If still unknown, the page asks the client to name the deciders.")
        notes += [f"{items[key]['name']}: still {override['status'].replace('_', ' ')}? It was set by hand and has not been touched since the last update"
                 for key, override in draft["overrides"].items()
                 if override["status"] != "completed" and before.get(key) == override]
        notes += [f"{path} says {found.group()}: is the client meant to read it?"
                  for path, text in client_words(plan, draft, "updates/draft.json", self.project())
                  for found in DOUBTFUL_WORDS.finditer(text)]
        return notes

    def checked_plan(self) -> dict[str, Any]:
        """The current plan, once it and the project are sound."""
        c = Check()
        project = self.project()
        check_project(project, c)
        c.raise_if_any()
        plan = self.plan()
        check_plan(plan, project, c)
        c.raise_if_any()
        return plan

    def check(self, include_draft: bool = True) -> None:
        """Check the folder, stage by stage, since each stage relies on the one before. Raises
        DataError listing every problem in the first stage that has any.

        Without the draft, the current plan is left out too: a published update holds its own, so a
        plan half way through an edit never stops the client page.
        """
        c = Check()
        project = self.project()
        check_project(project, c)
        c.raise_if_any()
        plan = self.checked_plan() if include_draft else {}

        previous: tuple[str, dict[str, Any]] | None = None
        for publication_id, update in self.publications():
            where = f"updates/published/{publication_id}.json"
            self._check_one(update, plan, project, c, where, previous)
            if update.get("state") != "published":
                c.fail(f"{where}.state", "a file in published/ must be a published update")
            elif update.get("published_at") != _publication_time(publication_id):
                c.fail(f"{where}.published_at", "must match the file name")
            previous = (publication_id, update)
        c.raise_if_any()

        draft = self.draft() if include_draft else None
        if draft is not None:
            where = "updates/draft.json"
            self._check_one(draft, plan, project, c, where, previous)
            if draft.get("state") != "draft":
                c.fail(f"{where}.state", "must be draft")
            if previous is not None and not c.problems:
                self._check_replanning(plan, previous[1]["plan"], c)
        c.raise_if_any()

    def _check_one(self, update: Any, plan: dict[str, Any], project: dict[str, Any], c: Check,
                   where: str, previous: tuple[str, dict[str, Any]] | None) -> None:
        before = len(c.problems)
        check_update(update, plan, project, c, where)
        if len(c.problems) > before:
            return
        expected = {"id": previous[0], "published_at": previous[1]["published_at"]} if previous else None
        if update["compared_to"] != expected:
            c.fail(f"{where}.compared_to",
                   f"must be {json.dumps(expected)}: the publication just before it"
                   + (". Two updates were published from the same one: keep the earlier, take this file out, and publish "
                      "this week's again with `start`" if update["state"] == "published" else "") if expected
                   else "must be null: there is no earlier publication")
        if previous and date.fromisoformat(update["as_of"]) < date.fromisoformat(previous[1]["as_of"]):
            c.fail(f"{where}.as_of", f"is before the previous update's date, {previous[1]['as_of']}")
        # With no problems before this update, the previous one passed its check and its snapshot is sound.
        if previous and before == 0:
            check_cdrs_kept(previous[1]["records"], update["records"], c, f"{where}.records.cdrs")
            check_key_dates_kept(previous[1]["records"], update["records"], c, f"{where}.records.key_dates")
        frozen = update["plan"] if update["state"] == "published" else plan
        # Only while it can still be edited: a published update passed the rules of its day and is never changed.
        if update["state"] == "draft":
            check_client_text(plan, update, c, where, project)
        statuses = resolve(frozen, update, c, where)
        for place, blocker in enumerate(update["blockers"]):
            if "deliverable" in blocker and statuses[blocker["deliverable"]]["status"] == "completed":
                c.fail(f"{where}.blockers[{place}]",
                       "the deliverable it waits for is complete: clear the blocker or the status")

    def _check_replanning(self, plan: dict[str, Any], published_plan: dict[str, Any], c: Check) -> None:
        """A task whose dates moved since the last publication must record the old dates and why."""
        old_dates = {t["id"]: (t["start"], t["end"]) for g in published_plan["groups"] for t in g["tasks"]}
        old_changes = task_changes(published_plan)
        for group in plan["groups"]:
            for task in group["tasks"]:
                if task["id"] not in old_dates:
                    continue
                changes, recorded = task.get("changes", []), old_changes[task["id"]]
                if changes[:len(recorded)] != recorded:
                    c.fail(f"plan.json: task '{task['id']}'",
                           "its published changes entries were edited or removed: put them back, and add new ones after")
                    continue
                if old_dates[task["id"]] == (task["start"], task["end"]):
                    continue
                # Moved twice since the last update, it has two new entries: the first holds the published dates.
                first = changes[len(recorded)] if len(changes) > len(recorded) else None
                if first is None or (first["start_was"], first["end_was"]) != old_dates[task["id"]]:
                    was_start, was_end = old_dates[task["id"]]
                    c.fail(f"plan.json: task '{task['id']}'",
                           f"moved from {was_start} - {was_end} since the last update: add a changes "
                           f"entry with those dates and the reason")

    def snapshot(self, update: dict[str, Any]) -> Snapshot:
        """An update with its statuses resolved, against its frozen plan if it is published."""
        plan = update["plan"] if update["state"] == "published" else self.plan()
        records = update["records"]
        return Snapshot(plan, resolve(plan, update), records["cdrs"], records["key_dates"], update["blockers"])

    # --- the weekly steps -------------------------------------------------------------------------

    def start(self, as_of: date, now: datetime) -> dict[str, Any]:
        """Begin this week's draft from the last published update.

        Blockers, risks, questions, overrides and leave not yet over carry forward for the grilling to
        confirm or clear. The headline, changes, issue states and register snapshot start empty: the
        skill fills them from this week's sources, and `check` fails until it has, so last week's
        decisions are never published as this week's.
        """
        if self.draft_path.exists():
            raise FileExistsError("updates/draft.json already exists: carry on with it, or delete it to start again")
        publications = self.publications()
        last = publications[-1] if publications else None
        draft = {
            "schema_version": SCHEMA_VERSION,
            "kind": "progress-update",
            "state": "draft",
            "as_of": as_of.isoformat(),
            "generated_at": _utc(now),
            "published_at": None,
            "compared_to": {"id": last[0], "published_at": last[1]["published_at"]} if last else None,
            "headline": "",
            "changes": [],
            "issue_states": {},
            "overrides": dict(last[1]["overrides"]) if last else {},
            "blockers": list(last[1]["blockers"]) if last else [],
            "risks": list(last[1]["risks"]) if last else [],
            "questions": list(last[1]["questions"]) if last else [],
            "records": None,
            "leave": [entry for entry in last[1]["leave"] if entry["end"] >= as_of.isoformat()] if last else [],
        }
        self._write(self.draft_path, draft)
        return draft

    def records(self, cdr: Path | None, key_dates: Path | None, ddr: Path | None, now: datetime, *,
                no_cdr: bool = False, no_key_dates: bool = False, no_ddr: bool = False) -> dict[str, Any]:
        """Snapshot the client decision and key dates registers into the draft.

        The person's agent fetches the registers from the project's records branch and passes their
        paths. This step only reads them; the registers are written by other skills. A register the
        draft or the last published update holds rows from is dropped only when no_cdr or no_key_dates
        says so, and no row in the last published update may go missing, so the client page never
        loses a decision or a key date.
        """
        draft = self._require_draft()
        c = Check()
        publications = self.publications()
        held = draft["records"] or (publications[-1][1]["records"] if publications else None)
        for path, dropped, key, flag in ((cdr, no_cdr, "cdrs", "cdr"), (key_dates, no_key_dates, "key_dates", "key-dates")):
            if path is None and not dropped and held is not None and held[key]:
                c.fail(f"--{flag}", f"is not given, but this project's updates hold {len(held[key])} rows from that register: "
                                    f"pass it, or --no-{flag} if the project really has none")
        c.raise_if_any()
        records = read_records(cdr, key_dates, ddr, no_ddr)
        if publications:
            earlier = publications[-1][1]["records"]
            check_cdrs_kept(earlier, records, c, str(cdr) if cdr else "--no-cdr")
            check_key_dates_kept(earlier, records, c, str(key_dates) if key_dates else "--no-key-dates")
        c.raise_if_any()
        # Reading a register again, once a decision is recorded in it, is not reading every source again.
        if draft["records"] is None:
            draft["generated_at"] = _utc(now)
        draft["records"] = records
        self._write(self.draft_path, draft)
        return draft["records"]

    def tick(self, issue_states: dict[str, str], now: datetime) -> list[str]:
        """Record this week's Linear states for every issue the plan names.

        `issue_states` may hold more issues than the plan names; only the plan's are kept. An issue
        the plan names but the map lacks is an error: fetch it rather than guess, and give one Linear
        no longer has as "deleted". Returns notes for the grilling: deleted issues to drop from the
        plan, overrides whose issues have moved or now disagree with them, and items whose status
        now rests on fewer issues because some were cancelled.
        """
        draft = self._require_draft()
        plan = self.checked_plan()
        wanted = plan_issues(plan)
        missing = [issue for issue in wanted if issue not in issue_states]
        if missing:
            raise DataError([f"no Linear state given for {', '.join(missing)}: fetch these issues"])
        publications = self.publications()
        # The same states given again, after the plan changed, do not mean the sources were read again.
        recorded = draft["issue_states"]
        if not recorded or any(issue_states.get(issue, state) != state for issue, state in recorded.items()):
            draft["generated_at"] = _utc(now)
        draft["issue_states"] = {issue: issue_states[issue] for issue in wanted}
        self._write(self.draft_path, draft)
        states = draft["issue_states"]
        previous = publications[-1][1]["issue_states"] if publications else {}
        notes = []
        deleted = [issue for issue in wanted if states[issue] == "deleted"]
        if deleted:
            notes.append(f"Linear no longer has {', '.join(deleted)}: propose removing them from the plan.")
        subtasks = {task["id"]: task["subtasks"] for group in plan["groups"] for task in group["tasks"]}
        for item_id, issues in item_issues(plan).items():
            override = draft["overrides"].get(item_id)
            if override:
                # What it would show without the override: a task's steps can be held by overrides of their own.
                others = {key: value for key, value in draft["overrides"].items() if key != item_id}
                known = subtasks[item_id] if item_id in subtasks else issue_status(issues, states)
                said = resolve(plan, {"issue_states": states, "overrides": others}, Check())[item_id]["status"]
                if publications and any(previous.get(i) != states[i] for i in issues):
                    notes.append(f"Review override '{item_id}': its Linear issues have moved since the last update.")
                elif known and override["status"] not in (said, "blocked"):
                    source = "steps" if item_id in subtasks else "Linear issues"
                    notes.append(f"Review override '{item_id}': it holds {override['status']}, but its {source} say {said}.")
            elif item_id not in subtasks:
                dropped = [i for i in issues if states[i] in IGNORED and previous.get(i) != states[i]]
                if dropped and issue_status(issues, states):
                    notes.append(f"Check '{item_id}': {', '.join(dropped)} no longer counts "
                                 f"({', '.join(states[i] for i in dropped)}), so its other issues decide its status.")
        return notes

    def publish(self, now: datetime) -> str:
        """Freeze the draft as a published update. Returns its publication ID."""
        self.check()
        draft = self._require_draft()
        published_at = now.astimezone(UTC)
        publications = self.publications()
        if publications and _utc(published_at) < publications[-1][1]["published_at"]:
            raise DataError([f"the last update was published at {publications[-1][1]['published_at']}, after this machine's time: check its clock"])
        publication_id = published_at.strftime("%Y%m%dT%H%M%SZ")
        frozen = dict(draft)
        frozen["state"] = "published"
        frozen["published_at"] = _utc(published_at)
        frozen["plan"] = self.plan()
        frozen["project"] = {key: self.project()[key] for key in PUBLISHED_PROJECT}
        self.published.mkdir(parents=True, exist_ok=True)
        final = self.published / f"{publication_id}.json"
        temporary = self.published / f"{publication_id}.json.tmp"
        temporary.write_text(_serialise(frozen), encoding="utf-8")
        try:
            os.link(temporary, final)  # fails if the file exists, so a publication is never replaced
        finally:
            temporary.unlink()
        self.draft_path.unlink()
        return publication_id

    # --- helpers ----------------------------------------------------------------------------------

    def _require_draft(self) -> dict[str, Any]:
        draft = self.draft()
        if draft is None:
            raise FileNotFoundError("there is no updates/draft.json: run `start` first")
        return draft

    def _write(self, path: Path, value: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(_serialise(value), encoding="utf-8")
        temporary.replace(path)


def _moved_without_reason(published: dict[str, Any], plan: dict[str, Any]) -> list[str]:
    """Milestones and deliverables whose date moved: only a stage's move carries a reason, so the headline or a change must."""
    notes = []
    for kind, key in (("milestones", "date"), ("deliverables", "due")):
        was = {item["id"]: item[key] for item in published[kind]}
        notes += [f"{item['name']}: moved from {was[item['id']] or 'no date'} to {item[key] or 'no date'}. Does the update say why?"
                  for item in plan[kind] if was.get(item["id"], item[key]) != item[key]]
    return notes


def _publication_time(publication_id: str) -> str:
    """The published_at timestamp a publication file name stands for."""
    moment = datetime.strptime(publication_id, "%Y%m%dT%H%M%SZ")
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _utc(moment: datetime) -> str:
    if moment.utcoffset() is None:
        raise ValueError("timestamps must carry a time zone")
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _serialise(value: dict[str, Any]) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"
