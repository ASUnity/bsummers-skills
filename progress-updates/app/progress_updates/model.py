"""Read and check a project's progress folder against docs/data-contract.md.

Every check collects its problems instead of stopping at the first, so one run of
`progress-updates check` lists everything the skill has to fix. The checks read with `.get` so a
missing key is reported as a problem rather than raised as a KeyError.
"""

from __future__ import annotations

import csv
import json
import re
from collections.abc import Iterator
from datetime import date, datetime
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 3
STATUSES = ("not_started", "in_progress", "completed", "blocked")
ISSUE_STATES = ("triage", "backlog", "unstarted", "started", "completed", "canceled", "duplicate", "deleted")
SIDES = ("client", "unity", "third_party")
HEALTH = ("on_track", "at_risk", "off_track")
# The registers' formats are CDR-FORMAT.md and KEY-DATES-FORMAT.md in mattpocock-skills' design-decision.
CDR_COLUMNS = (
    "id",
    "status",
    "raised",
    "subject",
    "question",
    "options",
    "recommendation",
    "deciders",
    "decide_by",
    "decision",
    "rationale",
    "decided",
    "decided_by",
    "evidence",
    "milestone",
    "tracker_issue",
    "ddrs",
    "supersedes",
    "superseded_by",
)
CDR_STATUSES = ("open", "decided", "superseded")
KEY_DATE_COLUMNS = ("id", "deliverable", "planned_on", "deliver_on", "review_by", "reviewers", "status")
KEY_DATE_STATUSES = ("planned", "delivered", "reviewed")
BUILT = ("yes", "partial", "no")
# What a published update freezes of project.json, so a later change never alters a page already published.
PUBLISHED_PROJECT = ("name", "client", "start", "end")

_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_ISSUE_ID = re.compile(r"^[A-Z][A-Z0-9]*-[1-9]\d*$")
_CDR_ID = re.compile(r"^C\d+$")
_KEY_DATE_ID = re.compile(r"^K\d+$")
_DDR_LIST = re.compile(r"^D\d+(;D\d+)*$")
_PUBLICATION_ID = re.compile(r"^\d{8}T\d{6}Z$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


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
        {"schema_version", "id", "name", "client", "start", "end"},
        {"folio", "linear_workspace_url", "linear_project_url"},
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
    # A project tracked elsewhere, or nowhere, leaves both out and sets every status in the grilling.
    for key in ("linear_workspace_url", "linear_project_url"):
        if key in project:
            c.https(project[key], f"project.json.{key}")
    if "folio" in project:
        folio = c.mapping(project["folio"], "project.json.folio")
        c.exact_keys(folio, set(), {"internal_page_id", "client_page_id", "brief_page_id"}, "project.json.folio")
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


def _plan_items(plan: dict[str, Any]) -> list[Any]:
    """Every sub-task and deliverable of a plan not yet checked, as far as its shape can be read."""
    groups = [g for g in plan.get("groups") or [] if isinstance(g, dict)]
    tasks = [t for g in groups for t in g.get("tasks") or [] if isinstance(t, dict)]
    return [s for t in tasks for s in t.get("subtasks") or []] + list(plan.get("deliverables") or [])


def check_plan(plan: Any, project: dict[str, Any] | None, c: Check, where: str = "plan.json") -> None:
    """Check a plan. With a project, every date must also fall inside the engagement; a published
    update's frozen plan is checked without one, so moving the engagement never breaks history."""
    plan = c.mapping(plan, where)
    c.exact_keys(plan, {"schema_version", "groups", "milestones", "deliverables"}, set(), where)
    if plan.get("schema_version") != SCHEMA_VERSION:
        c.fail(f"{where}.schema_version", f"must be {SCHEMA_VERSION}")
    if project and "linear_workspace_url" not in project and any(
            item.get("issues") for item in _plan_items(plan) if isinstance(item, dict)):
        c.fail(where, "names Linear issues, but project.json has no linear_workspace_url to link them to")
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


def only_organisation(value: str, client: str) -> bool:
    """Whether an owner names an organisation where a person could be named, such as "Unity and the client"."""
    text = value.casefold()
    # Longest first, so "Unity Advisory" is taken whole and a client named "A & B" is not split.
    for organisation in sorted({client.casefold(), "unity advisory", "unity"}, key=len, reverse=True):
        text = re.sub(rf"\b{re.escape(organisation)}\b", "\0", text)
    return "\0" in {part.strip() for part in re.split(r",|&|/|\band\b", text)}


# --- the registers --------------------------------------------------------------------------------


def read_register(path: Path, columns: tuple[str, ...], exact: bool, c: Check) -> list[dict[str, str]]:
    """Read a register CSV whose header is `columns` exactly, or with exact=False includes them."""
    name = str(path)
    if not path.is_file():
        c.fail(name, "is missing")
        return []
    try:
        # utf-8-sig drops the byte-order mark Excel adds when it saves a CSV
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle)
            header = next(reader, [])
            if exact and tuple(header) != columns:
                c.fail(name, f"the header must be: {','.join(columns)}")
                return []
            if not set(columns) <= set(header):
                c.fail(name, f"the header must include: {','.join(columns)}")
                return []
            rows = []
            for line, row in enumerate(reader, start=2):
                if not any(row):
                    continue  # a blank line carries no row
                if len(row) != len(header):
                    c.fail(f"{name} line {line}", f"has {len(row)} fields, not {len(header)}")
                    continue
                rows.append(dict(zip(header, row, strict=True)))
    except UnicodeDecodeError:
        c.fail(name, "is not UTF-8 text: save it as UTF-8")
        return []
    return rows


def read_records(cdr: Path | None, key_dates: Path | None, ddr: Path | None,
                 no_ddr: bool = False) -> dict[str, Any]:
    """Snapshot the client decision and key dates registers for an update.

    A register not given counts as empty. The DDR register is needed only when a CDR in force names
    DDRs, and the snapshot keeps the production build state of just those DDRs that it still holds.
    With no_ddr the project keeps no DDR register, so `ddr_built` is null: build state is not tracked.
    """
    c = Check()
    cdrs = read_register(cdr, CDR_COLUMNS, True, c) if cdr else []
    dates = read_register(key_dates, KEY_DATE_COLUMNS, True, c) if key_dates else []
    c.raise_if_any()
    check_cdrs(cdrs, c, str(cdr))
    check_key_dates(dates, c, str(key_dates))
    c.raise_if_any()
    named = sorted(named_ddrs(cdrs))
    built: dict[str, str] | None = None if no_ddr else {}
    if built is not None and named and ddr is None:
        c.fail("--ddr", f"is needed, since the CDRs name {', '.join(named)}: pass the DDR register, "
                        "or --no-ddr if the project keeps none")
    elif built is not None and named and ddr is not None:
        rows = read_register(ddr, ("id", "built_production", "supersedes"), False, c)
        c.raise_if_any()
        for ddr_id in named:
            states = [c.one_of(row["built_production"], BUILT, f"{ddr} {row['id']}.built_production")
                      for row in _current_ddrs(ddr_id, rows)]
            if states:
                built[ddr_id] = "yes" if set(states) == {"yes"} else "no" if set(states) == {"no"} else "partial"
    c.raise_if_any()
    return {"cdrs": cdrs, "key_dates": dates, "ddr_built": built}


def _current_ddrs(ddr_id: str, rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """The register's rows that now stand for a DDR: whatever replaced it, else its own; none if it is lost.

    A replaced DDR is deleted from its register and named in its replacement's `supersedes`, while a
    CDR's `ddrs` only grows, so a CDR can name a DDR the register no longer has.
    """
    found: dict[str, dict[str, str]] = {}
    wanted, seen = [ddr_id], set()
    while wanted:
        current = wanted.pop()
        if current in seen:
            continue
        seen.add(current)
        replacements = [row["id"] for row in rows if current in row["supersedes"].split(";")]
        wanted += replacements
        if not replacements:
            found |= {row["id"]: row for row in rows if row["id"] == current}
    return list(found.values())


def cdr_ddrs(row: dict[str, str]) -> list[str]:
    """The DDR ids a checked CDR row names."""
    return row["ddrs"].split(";") if row["ddrs"] else []


def named_ddrs(rows: list[dict[str, str]]) -> set[str]:
    """The DDR ids named by CDR rows in force; a superseded row's DDRs are not read."""
    return {ddr_id for row in rows if row["status"] != "superseded" for ddr_id in cdr_ddrs(row)}


def check_cdrs_kept(earlier: dict[str, Any], later: dict[str, Any], c: Check, where: str) -> None:
    """A later register snapshot keeps every CDR an earlier one held, since the register never deletes a row."""
    kept = {row["id"] for row in later["cdrs"]}
    lost = [row["id"] for row in earlier["cdrs"] if row["id"] not in kept]
    if lost:
        c.fail(where, f"lacks {', '.join(lost)}, which the previous update holds: the register never "
                      f"deletes a row, so this is not the whole register")


def check_key_dates_kept(earlier: dict[str, Any], later: dict[str, Any], c: Check, where: str) -> None:
    """A later snapshot keeps every key date and the date it was first agreed for, so no slip disappears."""
    now = {row["id"]: row for row in later["key_dates"]}
    for row in earlier["key_dates"]:
        if row["id"] not in now:
            c.fail(where, f"lacks {row['id']}, which the previous update holds: this is not the whole register")
        elif now[row["id"]]["planned_on"] != row["planned_on"]:
            c.fail(where, f"{row['id']}.planned_on was {row['planned_on']} in the previous update: it is the date "
                          f"first agreed and is never edited; a move goes in deliver_on")


def cdr_chains(rows: list[dict[str, str]]) -> list[list[dict[str, str]]]:
    """Each decision's rows, oldest first, ending in its current row. The rows must pass check_cdrs."""
    by_id = {row["id"]: row for row in rows}
    chains = []
    for row in rows:
        if not row["superseded_by"]:
            chain = [row]
            while chain[0]["supersedes"]:
                chain.insert(0, by_id[chain[0]["supersedes"]])
            chains.append(chain)
    return chains


def check_cdrs(rows: list[dict[str, str]], c: Check, where: str) -> None:
    """Check the client decision register's rows against CDR-FORMAT.md."""
    before = len(c.problems)
    _check_register_ids(rows, _CDR_ID, "C1", c, where)
    by_id = {row["id"]: row for row in rows}
    for row in rows:
        path = f"{where} {row['id'] or '(no id)'}"
        status = c.one_of(row["status"], CDR_STATUSES, f"{path}.status")
        c.one_of(row["raised"], ("planned", "requested"), f"{path}.raised")
        c.text(row["subject"], f"{path}.subject")
        c.text(row["question"], f"{path}.question")
        deciders = _people(row["deciders"], c, f"{path}.deciders")
        decided_by = _people(row["decided_by"], c, f"{path}.decided_by")
        if row["decide_by"]:
            c.day(row["decide_by"], f"{path}.decide_by")
        if row["decided"] or status == "decided":
            c.day(row["decided"], f"{path}.decided")
        if status == "open":
            for column in ("decision", "rationale", "decided", "evidence"):
                if row[column].strip():
                    c.fail(f"{path}.{column}", "must be empty while the decision is open")
            if decided_by:
                c.fail(f"{path}.decided_by", "must be [] while the decision is open")
        if status == "decided":
            c.text(row["decision"], f"{path}.decision")
            if not deciders:
                c.fail(f"{path}.deciders", "must name the agreed deciders before the decision is made")
        if row["ddrs"] and not _DDR_LIST.fullmatch(row["ddrs"]):
            c.fail(f"{path}.ddrs", "must be DDR ids separated by semicolons, such as D12;D14")
        for column, partner in (("supersedes", "superseded_by"), ("superseded_by", "supersedes")):
            target = by_id.get(row[column]) if row[column] else None
            if row[column] and (target is None or target is row):
                c.fail(f"{path}.{column}", f"'{row[column]}' is not another row in the register")
            elif target is not None and target[partner] != row["id"]:
                c.fail(f"{path}.{column}", f"'{row[column]}' must name {row['id']} in its {partner}")
        if row["superseded_by"] and status != "superseded":
            c.fail(f"{path}.status", "must be superseded, since superseded_by names the row that replaced it")
        if status == "superseded" and not row["superseded_by"]:
            c.fail(f"{path}.superseded_by", "must name the row that replaced this one")
    if len(c.problems) == before:
        # Rows that pair up but loop back on each other never reach a current row, so no page would show them.
        shown = {row["id"] for chain in cdr_chains(rows) for row in chain}
        for row in rows:
            if row["id"] not in shown:
                c.fail(f"{where} {row['id']}.supersedes", "is part of a loop that never reaches a current row")


def check_key_dates(rows: list[dict[str, str]], c: Check, where: str) -> None:
    """Check the key dates register's rows against KEY-DATES-FORMAT.md."""
    _check_register_ids(rows, _KEY_DATE_ID, "K1", c, where)
    for row in rows:
        path = f"{where} {row['id'] or '(no id)'}"
        c.text(row["deliverable"], f"{path}.deliverable")
        # A review date is often agreed later than the delivery, so it may be empty until then.
        days = {column: c.day(row[column], f"{path}.{column}") if row[column] or column != "review_by" else None
                for column in ("planned_on", "deliver_on", "review_by")}
        if days["deliver_on"] and days["review_by"] and days["review_by"] < days["deliver_on"]:
            c.fail(f"{path}.review_by", "is before deliver_on: nobody can review it before it arrives")
        _people(row["reviewers"], c, f"{path}.reviewers")
        c.one_of(row["status"], KEY_DATE_STATUSES, f"{path}.status")


def check_records(value: Any, c: Check, where: str) -> None:
    """Check an update's snapshot of the registers, as the records step wrote it."""
    if value is None:
        c.fail(where, "is empty: run `progress-updates records` with the project's registers")
        return
    records = c.mapping(value, where)
    c.exact_keys(records, {"cdrs", "key_dates", "ddr_built"}, set(), where)
    cdrs = _register_rows(records.get("cdrs"), CDR_COLUMNS, c, f"{where}.cdrs")
    check_cdrs(cdrs, c, f"{where}.cdrs")
    check_key_dates(_register_rows(records.get("key_dates"), KEY_DATE_COLUMNS, c, f"{where}.key_dates"),
                    c, f"{where}.key_dates")
    if records.get("ddr_built") is None:
        return  # the project keeps no DDR register, so build state is not tracked
    built = c.mapping(records.get("ddr_built"), f"{where}.ddr_built")
    named = named_ddrs(cdrs)
    for ddr_id, state in built.items():
        if ddr_id not in named:
            c.fail(f"{where}.ddr_built.{ddr_id}", "is not named by any CDR in force")
        c.one_of(state, BUILT, f"{where}.ddr_built.{ddr_id}")


def _register_rows(value: Any, columns: tuple[str, ...], c: Check, path: str) -> list[dict[str, str]]:
    """Register rows kept in an update; each must have exactly the register's columns, as text."""
    rows = c.array(value, path)
    if all(isinstance(row, dict) and set(row) == set(columns) and all(isinstance(v, str) for v in row.values())
           for row in rows):
        return rows
    c.fail(path, "each row must have exactly the register's columns, as text")
    return []


def _check_register_ids(rows: list[dict[str, str]], pattern: re.Pattern[str], example: str, c: Check,
                        where: str) -> None:
    seen: set[str] = set()
    for row in rows:
        path = f"{where} {row['id'] or '(no id)'}"
        if not pattern.fullmatch(row["id"]):
            c.fail(path, f"id must look like {example}")
        elif row["id"] in seen:
            c.fail(path, "id is used twice")
        seen.add(row["id"])


def _people(value: str, c: Check, path: str) -> list[Any]:
    """A register cell holding a JSON list of {"name", "role"}, such as deciders or reviewers."""
    try:
        people = json.loads(value)
    except json.JSONDecodeError:
        c.fail(path, 'must be a JSON list of {"name": ..., "role": ...}')
        return []
    for index, person_value in enumerate(c.array(people, path)):
        person = c.mapping(person_value, f"{path}[{index}]")
        c.exact_keys(person, {"name", "role"}, set(), f"{path}[{index}]")
        c.text(person.get("name"), f"{path}[{index}].name")
        c.text(person.get("role"), f"{path}[{index}].role")
    return people if isinstance(people, list) else []


# --- updates --------------------------------------------------------------------------------------


def check_overrides(value: Any, ids: dict[str, str], c: Check, where: str) -> None:
    for item_id, override_value in c.mapping(value, where).items():
        path = f"{where}.{item_id}"
        if ids.get(item_id) not in ("subtask", "deliverable", "task", "milestone"):
            c.fail(path, "is not a sub-task, deliverable, task or milestone in the plan")
        override = c.mapping(override_value, path)
        c.exact_keys(override, {"status", "reason", "since"}, set(), path)
        c.one_of(override.get("status"), STATUSES, f"{path}.status")
        c.text(override.get("reason"), f"{path}.reason")
        c.day(override.get("since"), f"{path}.since")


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
                "risks", "questions", "records", "leave"}
    plan = current_plan
    if state == "published":
        required |= {"plan", "project"}
        frozen = c.mapping(update.get("project"), f"{where}.project")
        c.exact_keys(frozen, set(PUBLISHED_PROJECT), set(), f"{where}.project")
        for key in ("name", "client"):
            c.text(frozen.get(key), f"{where}.project.{key}")
        for key in ("start", "end"):
            c.day(frozen.get(key), f"{where}.project.{key}")
        before = len(c.problems)
        check_plan(update.get("plan"), None, c, f"{where}.plan")
        if len(c.problems) > before:
            return
        plan = update["plan"]
    c.exact_keys(update, required, {"health"}, where)
    if "health" in update:
        health = c.mapping(update["health"], f"{where}.health")
        c.exact_keys(health, {"status", "reason"}, set(), f"{where}.health")
        c.one_of(health.get("status"), HEALTH, f"{where}.health.status")
        c.text(health.get("reason"), f"{where}.health.reason")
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
            c.fail(f"{where}.issue_states.{issue}", "is not named in the plan: after a plan change, run tick again")
        c.one_of(state_type, ISSUE_STATES, f"{where}.issue_states.{issue}")

    ids = plan_ids(plan)
    check_overrides(update.get("overrides"), ids, c, f"{where}.overrides")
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

    check_records(update.get("records"), c, f"{where}.records")
    leave = _check_items(update.get("leave"), f"{where}.leave", c,
                         {"id", "name", "side", "start", "end"}, set(), {"name"})
    for index, entry in enumerate(leave):
        path = f"{where}.leave[{index}]"
        c.one_of(entry.get("side"), ("unity", "client"), f"{path}.side")
        first = c.day(entry.get("start"), f"{path}.start")
        last = c.day(entry.get("end"), f"{path}.end")
        if first and last and last < first:
            c.fail(f"{path}.end", "must not be before start")


# Another tracker's ticket, what may be a DDR id (or Dynamics' D365), or an amount of money: often a slip in a
# client's update, sometimes meant, so it is asked about.
DOUBTFUL_WORDS = re.compile(
    r"\b[A-Z][A-Z0-9]*-[1-9]\d*\b|\bD[1-9]\d*\b"
    r"|[$£€]\s*\d[\d,.]*(?:k|m|bn)?\b|\b(?:GBP|USD|EUR)\s*\d[\d,.]*(?:k|m|bn)?\b"
    r"|\b\d[\d,.]*\s*(?:k|m|bn|thousand|million)?\s*(?:GBP|USD|EUR|pounds|euros?|dollars)\b")

# Keys whose values never reach the client page, or hold IDs the page turns into names.
_NOT_CLIENT_TEXT = frozenset({
    "id", "issues", "issue_states", "overrides", "holds_up", "task", "compared_to", "ddr_built",
    "tracker_issue", "ddrs", "supersedes", "superseded_by",
})


def check_client_text(plan: dict[str, Any], update: dict[str, Any], c: Check, where: str,
                      project: dict[str, Any]) -> None:
    """Refuse a tracker issue, a Linear address or one of the register's DDR ids in words the client will read, the masthead included."""
    prefixes = sorted({issue.split("-")[0] for issue in plan_issues(plan)})
    issue = rf"(?i:\b(?:{'|'.join(prefixes)})-\d+\b)|" if prefixes else ""
    records = update["records"]
    ddrs = sorted({ddr for row in records["cdrs"] for ddr in cdr_ddrs(row)} | set(records["ddr_built"] or ()))
    ddr = rf"|\b(?:{'|'.join(ddrs)})\b" if ddrs else ""
    internal = re.compile(rf"{issue}(?i:linear\.app){ddr}")

    for path, text in client_words(plan, update, where, project):
        if found := internal.search(text):
            c.fail(path, f"names {found.group()}, which the client would read: say it in words")


def client_words(plan: dict[str, Any], update: dict[str, Any], where: str,
                 project: dict[str, Any]) -> Iterator[tuple[str, str]]:
    """Every piece of a draft's text that reaches the client, with the path it sits at."""
    def walk(value: Any, path: str) -> Iterator[tuple[str, str]]:
        if isinstance(value, dict):
            for key, item in value.items():
                if key not in _NOT_CLIENT_TEXT:
                    yield from walk(item, f"{path}.{key}")
        elif isinstance(value, list):
            for index, item in enumerate(value):
                yield from walk(item, f"{path}[{index}]")
        elif isinstance(value, str):
            yield path, value

    yield from walk(plan, "plan.json")
    yield from walk({key: project[key] for key in ("client", "name")}, "project.json")
    yield from walk(update, where)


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
        with path.open(encoding="utf-8-sig") as handle:
            return json.load(handle)
    except FileNotFoundError as error:
        raise DataError([f"{name}: is missing"]) from error
    except UnicodeDecodeError as error:
        raise DataError([f"{name}: is not saved as UTF-8: save it again in that encoding"]) from error
    except json.JSONDecodeError as error:
        raise DataError([f"{name}: is not valid JSON ({error.msg}, line {error.lineno})"]) from error


def publication_id_ok(value: str) -> bool:
    return bool(_PUBLICATION_ID.fullmatch(value))
