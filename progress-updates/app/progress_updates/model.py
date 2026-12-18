"""Read and check a project's progress folder against docs/data-contract.md.

Every check collects its problems instead of stopping at the first, so one run of
`progress-updates check` lists everything the skill has to fix. The checks read with `.get` so a
missing key is reported as a problem rather than raised as a KeyError.
"""

from __future__ import annotations

import csv
import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 2
STATUSES = ("not_started", "in_progress", "completed", "blocked")
ISSUE_STATES = ("triage", "backlog", "unstarted", "started", "completed", "canceled", "duplicate")
DECISION_STATUSES = ("open", "decided", "reopened", "withdrawn")
DECISION_COLUMNS = (
    "id",
    "status",
    "title",
    "decision_owner",
    "consulted",
    "needed_by",
    "unlocks",
    "options",
    "decision",
    "decided_on",
    "decided_by",
    "locks_at",
    "reopen_if",
    "source",
    "supersedes",
    "requested_by",
    "requested_on",
    "rework_days",
)
SIDES = ("client", "unity", "third_party")

_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_ISSUE_ID = re.compile(r"^[A-Z][A-Z0-9]*-[1-9]\d*$")
_CDR_ID = re.compile(r"^CDR-[1-9]\d*$")
_PUBLICATION_ID = re.compile(r"^\d{8}T\d{6}Z$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_DAYS = re.compile(r"^\d+(\.\d+)?$")


class DataError(ValueError):
    """The folder does not match the data contract. Carries every problem found."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems


class Check:
    """Collects problems, each prefixed with the path of the value at fault."""

    def __init__(self) -> None:
        self.problems: list[str] = []

    def fail(self, path: str, message: str) -> None:
        self.problems.append(f"{path}: {message}")

    def raise_if_any(self) -> None:
        if self.problems:
            raise DataError(self.problems)

    def mapping(self, value: Any, path: str) -> dict[str, Any]:
        if isinstance(value, dict):
            return value
        self.fail(path, "must be an object")
        return {}

    def array(self, value: Any, path: str) -> list[Any]:
        if isinstance(value, list):
            return value
        self.fail(path, "must be an array")
        return []

    def text(self, value: Any, path: str) -> str:
        if isinstance(value, str) and value.strip():
            return value
        self.fail(path, "must be non-empty text")
        return ""

    def optional_text(self, value: Any, path: str) -> str | None:
        return None if value is None else self.text(value, path)

    def ident(self, value: Any, path: str) -> str:
        if isinstance(value, str) and _ID.fullmatch(value):
            return value
        self.fail(path, "must be an ID of lowercase letters, digits and hyphens")
        return ""

    def day(self, value: Any, path: str) -> date | None:
        if isinstance(value, str) and _DATE.fullmatch(value):
            try:
                return date.fromisoformat(value)
            except ValueError:
                pass  # the format matched but the date does not exist, such as 2027-02-30
        self.fail(path, "must be a date, YYYY-MM-DD")
        return None

    def timestamp(self, value: Any, path: str) -> None:
        if isinstance(value, str) and _TIMESTAMP.fullmatch(value):
            try:
                datetime.fromisoformat(value)
                return
            except ValueError:
                pass  # the format matched but the moment does not exist
        self.fail(path, "must be a UTC timestamp, YYYY-MM-DDTHH:MM:SSZ")

    def https(self, value: Any, path: str) -> None:
        if not (isinstance(value, str) and value.startswith("https://")):
            self.fail(path, "must be an https:// address")

    def one_of(self, value: Any, allowed: tuple[str, ...], path: str) -> str:
        if isinstance(value, str) and value in allowed:
            return value
        self.fail(path, f"must be one of {', '.join(allowed)}")
        return ""

    def exact_keys(self, value: dict[str, Any], required: set[str], optional: set[str], path: str) -> None:
        missing = required - value.keys()
        unknown = value.keys() - required - optional
        for key in sorted(missing):
            self.fail(f"{path}.{key}", "is missing")
        for key in sorted(unknown):
            self.fail(f"{path}.{key}", "is not part of the data contract")


# --- project.json ---------------------------------------------------------------------------------


def check_project(project: Any, c: Check) -> None:
    project = c.mapping(project, "project.json")
    c.exact_keys(
        project,
        {"schema_version", "id", "name", "client", "start", "end", "linear_workspace_url",
         "linear_project_url"},
        {"folio"},
        "project.json",
    )
    if project.get("schema_version") != SCHEMA_VERSION:
        c.fail("project.json.schema_version", f"must be {SCHEMA_VERSION}")
    c.ident(project.get("id"), "project.json.id")
    c.text(project.get("name"), "project.json.name")
    c.text(project.get("client"), "project.json.client")
    start = c.day(project.get("start"), "project.json.start")
    end = c.day(project.get("end"), "project.json.end")
    if start and end and end < start:
        c.fail("project.json.end", "must not be before start")
    c.https(project.get("linear_workspace_url"), "project.json.linear_workspace_url")
    c.https(project.get("linear_project_url"), "project.json.linear_project_url")
    if "folio" in project:
        folio = c.mapping(project["folio"], "project.json.folio")
        c.exact_keys(folio, set(), {"internal_page_id", "client_page_id"}, "project.json.folio")
        for key, value in folio.items():
            c.text(value, f"project.json.folio.{key}")


# --- plan.json ------------------------------------------------------------------------------------


def plan_ids(plan: dict[str, Any]) -> dict[str, str]:
    """Every ID in a checked plan, mapped to its kind. Overrides and blockers refer to these."""
    ids: dict[str, str] = {}
    for group in plan["groups"]:
        ids[group["id"]] = "group"
        for task in group["tasks"]:
            ids[task["id"]] = "task"
            for subtask in task["subtasks"]:
                ids[subtask["id"]] = "subtask"
    for milestone in plan["milestones"]:
        ids[milestone["id"]] = "milestone"
    for deliverable in plan["deliverables"]:
        ids[deliverable["id"]] = "deliverable"
    return ids


def item_issues(plan: dict[str, Any]) -> dict[str, list[str]]:
    """The Linear issues behind each sub-task, task (all its sub-tasks') and deliverable of a checked plan."""
    found: dict[str, list[str]] = {}
    for group in plan["groups"]:
        for task in group["tasks"]:
            found[task["id"]] = []
            for subtask in task["subtasks"]:
                found[subtask["id"]] = subtask["issues"]
                found[task["id"]] += subtask["issues"]
    for deliverable in plan["deliverables"]:
        found[deliverable["id"]] = deliverable["issues"]
    return found


def plan_issues(plan: dict[str, Any]) -> list[str]:
    """Every Linear issue a checked plan names, in plan order, without repeats."""
    issues: list[str] = []
    for item_issue_list in item_issues(plan).values():
        for issue in item_issue_list:
            if issue not in issues:
                issues.append(issue)
    return issues


def check_plan(plan: Any, project: dict[str, Any] | None, c: Check, where: str = "plan.json") -> None:
    """Check a plan. With a project, every date must also fall inside the engagement; a published
    update's frozen plan is checked without one, so moving the engagement never breaks history."""
    plan = c.mapping(plan, where)
    c.exact_keys(plan, {"schema_version", "groups", "milestones", "deliverables"}, {"decision_owners"}, where)
    for o_index, owner_value in enumerate(c.array(plan.get("decision_owners", []), f"{where}.decision_owners")):
        o_path = f"{where}.decision_owners[{o_index}]"
        owner = c.mapping(owner_value, o_path)
        c.exact_keys(owner, {"area", "owner", "consulted"}, set(), o_path)
        c.text(owner.get("area"), f"{o_path}.area")
        c.text(owner.get("owner"), f"{o_path}.owner")
        for n_index, name in enumerate(c.array(owner.get("consulted"), f"{o_path}.consulted")):
            c.text(name, f"{o_path}.consulted[{n_index}]")
    if plan.get("schema_version") != SCHEMA_VERSION:
        c.fail(f"{where}.schema_version", f"must be {SCHEMA_VERSION}")
    start = date.fromisoformat(project["start"]) if project else None
    end = date.fromisoformat(project["end"]) if project else None
    seen: set[str] = set()

    def unique(value: Any, path: str) -> str:
        ident = c.ident(value, path)
        if ident and ident in seen:
            c.fail(path, f"'{ident}' is used twice; every ID in the plan must be unique")
        seen.add(ident)
        return ident

    def in_engagement(day: date | None, path: str) -> None:
        if day and start and end and not start <= day <= end:
            c.fail(path, f"{day} is outside the engagement ({start} to {end})")

    def issues(value: Any, path: str) -> None:
        for index, issue in enumerate(c.array(value, path)):
            if not (isinstance(issue, str) and _ISSUE_ID.fullmatch(issue)):
                c.fail(f"{path}[{index}]", "must be a Linear issue ID such as UA-12")

    groups = c.array(plan.get("groups"), f"{where}.groups")
    if not groups:
        c.fail(f"{where}.groups", "must not be empty")
    task_ids: set[str] = set()
    for g_index, group_value in enumerate(groups):
        g_path = f"{where}.groups[{g_index}]"
        group = c.mapping(group_value, g_path)
        c.exact_keys(group, {"id", "name", "tasks"}, {"summary"}, g_path)
        unique(group.get("id"), f"{g_path}.id")
        c.text(group.get("name"), f"{g_path}.name")
        c.optional_text(group.get("summary"), f"{g_path}.summary")
        tasks = c.array(group.get("tasks"), f"{g_path}.tasks")
        if not tasks:
            c.fail(f"{g_path}.tasks", "must not be empty")
        for t_index, task_value in enumerate(tasks):
            t_path = f"{g_path}.tasks[{t_index}]"
            task = c.mapping(task_value, t_path)
            c.exact_keys(task, {"id", "name", "start", "end", "subtasks"}, {"changes", "summary"}, t_path)
            task_ids.add(unique(task.get("id"), f"{t_path}.id"))
            c.text(task.get("name"), f"{t_path}.name")
            c.optional_text(task.get("summary"), f"{t_path}.summary")
            t_start = c.day(task.get("start"), f"{t_path}.start")
            t_end = c.day(task.get("end"), f"{t_path}.end")
            in_engagement(t_start, f"{t_path}.start")
            in_engagement(t_end, f"{t_path}.end")
            if t_start and t_end and t_end < t_start:
                c.fail(f"{t_path}.end", "must not be before start")
            previous_on: date | None = None
            for ch_index, change_value in enumerate(c.array(task.get("changes", []), f"{t_path}.changes")):
                ch_path = f"{t_path}.changes[{ch_index}]"
                change = c.mapping(change_value, ch_path)
                c.exact_keys(change, {"on", "start_was", "end_was", "reason"}, set(), ch_path)
                on = c.day(change.get("on"), f"{ch_path}.on")
                was_start = c.day(change.get("start_was"), f"{ch_path}.start_was")
                was_end = c.day(change.get("end_was"), f"{ch_path}.end_was")
                if was_start and was_end and was_end < was_start:
                    c.fail(f"{ch_path}.end_was", "must not be before start_was")
                c.text(change.get("reason"), f"{ch_path}.reason")
                if on and previous_on and on < previous_on:
                    c.fail(f"{ch_path}.on", "changes must be in date order, oldest first")
                previous_on = on or previous_on
            for s_index, subtask_value in enumerate(c.array(task.get("subtasks"), f"{t_path}.subtasks")):
                s_path = f"{t_path}.subtasks[{s_index}]"
                subtask = c.mapping(subtask_value, s_path)
                c.exact_keys(subtask, {"id", "name", "issues"}, set(), s_path)
                unique(subtask.get("id"), f"{s_path}.id")
                c.text(subtask.get("name"), f"{s_path}.name")
                issues(subtask.get("issues"), f"{s_path}.issues")

    for m_index, milestone_value in enumerate(c.array(plan.get("milestones"), f"{where}.milestones")):
        m_path = f"{where}.milestones[{m_index}]"
        milestone = c.mapping(milestone_value, m_path)
        c.exact_keys(milestone, {"id", "name", "date"}, {"detail", "when"}, m_path)
        unique(milestone.get("id"), f"{m_path}.id")
        c.text(milestone.get("name"), f"{m_path}.name")
        in_engagement(c.day(milestone.get("date"), f"{m_path}.date"), f"{m_path}.date")
        c.optional_text(milestone.get("detail"), f"{m_path}.detail")
        c.optional_text(milestone.get("when"), f"{m_path}.when")

    for d_index, deliverable_value in enumerate(c.array(plan.get("deliverables"), f"{where}.deliverables")):
        d_path = f"{where}.deliverables[{d_index}]"
        deliverable = c.mapping(deliverable_value, d_path)
        c.exact_keys(deliverable, {"id", "name", "from", "due", "issues"}, {"owner", "when", "task"}, d_path)
        unique(deliverable.get("id"), f"{d_path}.id")
        c.text(deliverable.get("name"), f"{d_path}.name")
        side = c.one_of(deliverable.get("from"), ("unity", "client"), f"{d_path}.from")
        if side == "client":
            c.text(deliverable.get("owner"), f"{d_path}.owner")
        else:
            c.optional_text(deliverable.get("owner"), f"{d_path}.owner")
        if deliverable.get("due") is not None:
            in_engagement(c.day(deliverable["due"], f"{d_path}.due"), f"{d_path}.due")
        elif "when" in deliverable:
            c.fail(f"{d_path}.when", "needs a due date to stand for")
        c.optional_text(deliverable.get("when"), f"{d_path}.when")
        if "task" in deliverable and not (isinstance(deliverable["task"], str) and deliverable["task"] in task_ids):
            c.fail(f"{d_path}.task", f"{deliverable['task']!r} is not a task in the plan")
        issues(deliverable.get("issues"), f"{d_path}.issues")


# --- decisions.csv --------------------------------------------------------------------------------


def read_decisions(path: Path, c: Check) -> list[dict[str, str]]:
    """Read the decision record. The file is required; a project with no decisions has the header only."""
    if not path.exists():
        c.fail("decisions.csv", "is missing: create it with the header row")
        return []
    # utf-8-sig drops the byte-order mark Excel adds when it saves a CSV
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if header is None or tuple(header) != DECISION_COLUMNS:
            c.fail("decisions.csv", f"the header must be: {','.join(DECISION_COLUMNS)}")
            return []
        rows = []
        for line, row in enumerate(reader, start=2):
            if len(row) != len(DECISION_COLUMNS):
                c.fail(f"decisions.csv line {line}", f"has {len(row)} fields, not {len(DECISION_COLUMNS)}")
                continue
            rows.append(dict(zip(DECISION_COLUMNS, row, strict=True)))
    return rows


def _named_people(value: str, client: str, path: str, c: Check) -> None:
    """Fail an owner or decider given only as an organisation: the client must know whom to ask."""
    text = value.casefold()
    # Longest first, so "Unity Advisory" is taken whole and a client named "A & B" is not split.
    for organisation in sorted({client.casefold(), "unity advisory", "unity"}, key=len, reverse=True):
        text = re.sub(rf"\b{re.escape(organisation)}\b", "\0", text)
    if "\0" in {part.strip() for part in re.split(r",|&|/|\band\b", text)}:
        c.fail(path, f"'{value}' names an organisation: name the person or people who decide")


def check_decisions(rows: list[dict[str, str]], plan: dict[str, Any], client: str, c: Check,
                    where: str = "decisions.csv") -> None:
    """Check the decision record against a checked plan.

    A decided row records the decision. To reverse one, the old row becomes `reopened` (keeping
    what was decided) and a new row, `open` until it is decided again, names it in `supersedes`.
    That new row is a change: it records who asked for it, when, and the extra work it caused.
    """
    milestones = {m["id"] for m in plan["milestones"]}
    by_id = {row["id"]: row for row in rows}
    seen: set[str] = set()
    for row in rows:
        path = f"{where} {row['id'] or '(no id)'}"
        if not _CDR_ID.fullmatch(row["id"]):
            c.fail(path, "id must look like CDR-1")
        if row["id"] in seen:
            c.fail(path, "id is used twice")
        seen.add(row["id"])
        status = c.one_of(row["status"], DECISION_STATUSES, f"{path}.status")
        for column in ("title", "decision_owner", "source"):
            c.text(row[column], f"{path}.{column}")
        for column in ("decision_owner", "decided_by"):
            _named_people(row[column], client, f"{path}.{column}", c)
        for column in ("needed_by", "decided_on", "requested_on"):
            if row[column]:
                c.day(row[column], f"{path}.{column}")
        if row["rework_days"] and not _DAYS.fullmatch(row["rework_days"]):
            c.fail(f"{path}.rework_days", "must be a number of working days, such as 3 or 1.5")
        if row["supersedes"]:
            c.text(row["requested_by"], f"{path}.requested_by")
            c.text(row["requested_on"], f"{path}.requested_on")
        else:
            for column in ("requested_by", "requested_on", "rework_days"):
                if row[column].strip():
                    c.fail(f"{path}.{column}", "belongs only on a row that changes an earlier decision")
        if status == "open":
            for column in ("decision", "decided_on", "decided_by"):
                if row[column].strip():
                    c.fail(f"{path}.{column}", "must be empty while the decision is open")
        if status in ("decided", "reopened"):
            c.text(row["decision"], f"{path}.decision")
            c.day(row["decided_on"], f"{path}.decided_on")
            c.text(row["decided_by"], f"{path}.decided_by")
        if row["locks_at"] and row["locks_at"] not in milestones:
            c.fail(f"{path}.locks_at", f"'{row['locks_at']}' is not a milestone in the plan")
        if row["supersedes"]:
            replaced = by_id.get(row["supersedes"])
            if replaced is None or replaced is row:
                c.fail(f"{path}.supersedes", f"'{row['supersedes']}' is not another row in the record")
            elif replaced["status"] != "reopened":
                c.fail(f"{path}.supersedes", f"'{row['supersedes']}' must be marked reopened")


# --- updates --------------------------------------------------------------------------------------


def check_update(update: Any, current_plan: dict[str, Any], project: dict[str, Any], c: Check,
                 where: str) -> None:
    """Check one update's shape against a checked plan and project.

    A draft is checked against the current plan and the engagement dates; a published update only
    against the plan frozen inside it, so later plan or engagement changes never invalidate history.
    Whether every status can be worked out is checked by status.resolve.
    """
    update = c.mapping(update, where)
    state = c.one_of(update.get("state"), ("draft", "published"), f"{where}.state")
    required = {"schema_version", "kind", "state", "as_of", "generated_at", "published_at",
                "compared_to", "headline", "changes", "issue_states", "overrides", "blockers",
                "risks", "questions"}
    plan = current_plan
    if state == "published":
        required |= {"plan", "decisions"}
        before = len(c.problems)
        check_plan(update.get("plan"), None, c, f"{where}.plan")
        if len(c.problems) > before:
            return
        plan = update["plan"]
    c.exact_keys(update, required, set(), where)
    if update.get("schema_version") != SCHEMA_VERSION:
        c.fail(f"{where}.schema_version", f"must be {SCHEMA_VERSION}")
    if update.get("kind") != "progress-update":
        c.fail(f"{where}.kind", "must be progress-update")
    as_of = c.day(update.get("as_of"), f"{where}.as_of")
    if state == "draft" and as_of:
        start, end = date.fromisoformat(project["start"]), date.fromisoformat(project["end"])
        if not start <= as_of <= end:
            c.fail(f"{where}.as_of", f"{as_of} is outside the engagement ({start} to {end})")
    c.timestamp(update.get("generated_at"), f"{where}.generated_at")
    if state == "draft" and update.get("published_at") is not None:
        c.fail(f"{where}.published_at", "must be null in a draft")
    if state == "published":
        c.timestamp(update.get("published_at"), f"{where}.published_at")
    compared_to = update.get("compared_to")
    if compared_to is not None:
        comparison = c.mapping(compared_to, f"{where}.compared_to")
        c.exact_keys(comparison, {"id", "published_at"}, set(), f"{where}.compared_to")
        if not _PUBLICATION_ID.fullmatch(str(comparison.get("id"))):
            c.fail(f"{where}.compared_to.id", "must be a publication ID such as 20270108T160000Z")
        c.timestamp(comparison.get("published_at"), f"{where}.compared_to.published_at")
    c.text(update.get("headline"), f"{where}.headline")

    changes = c.array(update.get("changes"), f"{where}.changes")
    if len(changes) > 3:
        c.fail(f"{where}.changes", "holds at most three changes")
    for index, change_value in enumerate(changes):
        path = f"{where}.changes[{index}]"
        change = c.mapping(change_value, path)
        c.exact_keys(change, {"summary", "why_it_matters"}, set(), path)
        c.text(change.get("summary"), f"{path}.summary")
        c.text(change.get("why_it_matters"), f"{path}.why_it_matters")

    issue_states = c.mapping(update.get("issue_states"), f"{where}.issue_states")
    wanted = plan_issues(plan)
    missing = [issue for issue in wanted if issue not in issue_states]
    if missing:
        c.fail(f"{where}.issue_states", f"has no state for {', '.join(missing)}: read them from Linear")
    for issue, state_type in issue_states.items():
        if issue not in wanted:
            c.fail(f"{where}.issue_states.{issue}", "is not named in the plan")
        c.one_of(state_type, ISSUE_STATES, f"{where}.issue_states.{issue}")

    ids = plan_ids(plan)
    overrides = c.mapping(update.get("overrides"), f"{where}.overrides")
    for item_id, override_value in overrides.items():
        path = f"{where}.overrides.{item_id}"
        if ids.get(item_id) not in ("subtask", "deliverable", "task", "milestone"):
            c.fail(path, "is not a sub-task, deliverable, task or milestone in the plan")
        override = c.mapping(override_value, path)
        c.exact_keys(override, {"status", "reason", "since"}, set(), path)
        c.one_of(override.get("status"), STATUSES, f"{path}.status")
        c.text(override.get("reason"), f"{path}.reason")
        c.day(override.get("since"), f"{path}.since")

    deliverables = {d["id"]: d for d in plan["deliverables"]}
    # Only the summary and side are needed, as in the old tool; the rest shows when the team knows it.
    blockers = _check_items(update.get("blockers"), f"{where}.blockers", c,
                            {"id", "summary", "side"},
                            {"owner", "since", "holds_up", "why_it_matters", "deliverable"}, {"summary"})
    for index, blocker in enumerate(blockers):
        path = f"{where}.blockers[{index}]"
        side = c.one_of(blocker.get("side"), SIDES, f"{path}.side")
        for key in ("owner", "why_it_matters"):
            if key in blocker:
                c.text(blocker[key], f"{path}.{key}")
        since = c.day(blocker["since"], f"{path}.since") if "since" in blocker else None
        if since and as_of and since > as_of:
            c.fail(f"{path}.since", f"{since} is after the update's date, {as_of}")
        for task_id in c.array(blocker.get("holds_up", []), f"{path}.holds_up"):
            if not (isinstance(task_id, str) and ids.get(task_id) == "task"):
                c.fail(f"{path}.holds_up", f"{task_id!r} is not a task in the plan")
        if "deliverable" in blocker:
            target = blocker["deliverable"]
            deliverable = deliverables.get(target) if isinstance(target, str) else None
            if deliverable is None:
                c.fail(f"{path}.deliverable", f"{target!r} is not a deliverable in the plan")
            elif side != "client" or deliverable["from"] != "client":
                c.fail(f"{path}.deliverable", "only a client blocker can point at a client deliverable")
    _check_items(update.get("risks"), f"{where}.risks", c,
                 {"id", "summary", "impact", "mitigation", "owner"}, set(),
                 {"summary", "impact", "mitigation", "owner"})
    questions = _check_items(update.get("questions"), f"{where}.questions", c,
                             {"id", "question"}, {"answer_owner", "unlocks"}, {"question"})
    for index, question in enumerate(questions):
        for key in ("answer_owner", "unlocks"):
            if key in question:
                c.text(question[key], f"{where}.questions[{index}].{key}")

    if state == "published":
        rows = c.array(update.get("decisions"), f"{where}.decisions")
        if all(isinstance(r, dict) and set(r) == set(DECISION_COLUMNS)
               and all(isinstance(v, str) for v in r.values()) for r in rows):
            check_decisions(rows, plan, project["client"], c, f"{where}.decisions")
        else:
            c.fail(f"{where}.decisions", "each row must have exactly the decision record's columns, as text")


def _check_items(value: Any, path: str, c: Check, required: set[str], optional: set[str],
                 texts: set[str]) -> list[dict[str, Any]]:
    """Check a list of records with unique IDs; returns the records that are objects."""
    items = []
    seen: set[str] = set()
    for index, item_value in enumerate(c.array(value, path)):
        item_path = f"{path}[{index}]"
        item = c.mapping(item_value, item_path)
        c.exact_keys(item, required, optional, item_path)
        ident = c.ident(item.get("id"), f"{item_path}.id")
        if ident and ident in seen:
            c.fail(f"{item_path}.id", f"'{ident}' is used twice")
        seen.add(ident)
        for key in sorted(texts):
            c.text(item.get(key), f"{item_path}.{key}")
        if item:
            items.append(item)
    return items


# --- files ----------------------------------------------------------------------------------------


def read_json(path: Path, name: str) -> Any:
    """Read one JSON file, reporting a missing or malformed file as a problem with its name."""
    try:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError as error:
        raise DataError([f"{name}: is missing"]) from error
    except json.JSONDecodeError as error:
        raise DataError([f"{name}: is not valid JSON ({error.msg}, line {error.lineno})"]) from error


def publication_id_ok(value: str) -> bool:
    return bool(_PUBLICATION_ID.fullmatch(value))
