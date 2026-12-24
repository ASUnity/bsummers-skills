"""What moved between two updates, and how each task's dates have moved since the original plan."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

_DATE_KEYS = {"task": ("start", "end"), "deliverable": ("due",), "milestone": ("date",)}
_ORDER = {"not_started": 0, "in_progress": 1, "blocked": 1, "completed": 2}
MOVED_KEYS = ("completed", "started", "blocked", "unblocked", "went_back", "replanned", "added",
              "removed", "decided", "new_decisions", "changed", "restated", "key_dates", "blockers_raised",
              "blockers_cleared")


@dataclass(frozen=True)
class Snapshot:
    """One update with everything needed to compare it: its plan, statuses, register rows and blockers."""

    plan: dict[str, Any]
    statuses: dict[str, dict[str, Any]]
    cdrs: list[dict[str, str]]
    key_dates: list[dict[str, str]]
    blockers: list[dict[str, Any]]


def index(plan: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Every sub-task, task, deliverable and milestone by ID, with its kind and display names."""
    items: dict[str, dict[str, Any]] = {}
    for group in plan["groups"]:
        for task in group["tasks"]:
            items[task["id"]] = {"kind": "task", "name": task["name"], "group": group["name"],
                                 "start": task["start"], "end": task["end"]}
            for subtask in task["subtasks"]:
                items[subtask["id"]] = {"kind": "subtask", "name": subtask["name"],
                                        "task": task["name"]}
    for deliverable in plan["deliverables"]:
        items[deliverable["id"]] = {"kind": "deliverable", "name": deliverable["name"],
                                    "from": deliverable["from"], "due": deliverable["due"]}
    for milestone in plan["milestones"]:
        items[milestone["id"]] = {"kind": "milestone", "name": milestone["name"],
                                  "date": milestone["date"]}
    return items


def moved(before: Snapshot, after: Snapshot) -> dict[str, list[dict[str, Any]]]:
    """Everything that changed from one update to the next, grouped for the page's earlier updates."""
    old, new = index(before.plan), index(after.plan)
    result: dict[str, list[dict[str, Any]]] = {key: [] for key in MOVED_KEYS}

    def entry(item_id: str, item: dict[str, Any]) -> dict[str, Any]:
        found = {"id": item_id, "kind": item["kind"], "name": item["name"]}
        if "task" in item:
            found["task"] = item["task"]
        return found

    for item_id, item in new.items():
        previous = old.get(item_id)
        # An ID that now names a different kind of item is a removal and an addition.
        if previous is None or previous["kind"] != item["kind"]:
            result["added"].append(entry(item_id, item))
            continue
        # A milestone without an override has no status; it counts as not yet reached.
        was = before.statuses[item_id]["status"] or "not_started"
        now = after.statuses[item_id]["status"] or "not_started"
        if now != was:
            if now == "completed":
                result["completed"].append(entry(item_id, item))
            elif now == "blocked":
                result["blocked"].append(entry(item_id, item))
            elif was == "blocked":
                result["unblocked"].append(entry(item_id, item))
            elif _ORDER[now] < _ORDER[was]:
                result["went_back"].append(entry(item_id, item) | {"was": was, "now": now})
            else:
                result["started"].append(entry(item_id, item))
        keys = _DATE_KEYS.get(item["kind"], ())
        if any(previous[key] != item[key] for key in keys):
            replan = entry(item_id, item)
            replan["was"] = {key: previous[key] for key in keys}
            replan["now"] = {key: item[key] for key in keys}
            reason = _latest_reason(before.plan, after.plan, item_id)
            if reason:
                replan["reason"] = reason
            result["replanned"].append(replan)
    for item_id, item in old.items():
        if item_id not in new or new[item_id]["kind"] != item["kind"]:
            result["removed"].append(entry(item_id, item))

    # Each CDR row is listed under one kind at most: a reversal, then a decision, then a new question.
    old_cdrs = {row["id"]: row for row in before.cdrs}
    by_id = {row["id"]: row for row in after.cdrs}
    for row in after.cdrs:
        was = old_cdrs.get(row["id"])
        if was is None and row["status"] == "superseded" and not row["decision"]:
            continue  # asked and replaced since the last update, so no reader ever saw it
        summary = {"id": row["id"], "subject": row["subject"]}
        replaced = _replaced(row, by_id, old_cdrs) if was is None else None
        if replaced and replaced["decision"]:
            result["changed"].append(summary | {"supersedes": replaced["id"], "decision": row["decision"] or None})
        elif row["decision"] and not (was and was["decision"]):
            # Decided since the last update, even if it was reworded first or changed again after.
            result["decided"].append(summary | {"decision": row["decision"]})
        elif replaced:
            # Replacing a question nobody had decided, to move its date or reword it, changes no decision.
            result["restated"].append(summary | {"supersedes": replaced["id"], "decision": None})
        elif was is None:
            result["new_decisions"].append(summary | {"decide_by": row["decide_by"] or None})

    old_dates = {row["id"]: row for row in before.key_dates}
    for row in after.key_dates:
        was = old_dates.get(row["id"])
        if was is None or (was["deliver_on"], was["status"]) != (row["deliver_on"], row["status"]):
            result["key_dates"].append({
                "id": row["id"], "deliverable": row["deliverable"],
                "was_deliver_on": was["deliver_on"] if was else None, "deliver_on": row["deliver_on"],
                "was_status": was["status"] if was else None, "status": row["status"],
            })

    old_blockers = {b["id"] for b in before.blockers}
    new_blockers = {b["id"] for b in after.blockers}
    result["blockers_raised"] = [{"id": b["id"], "summary": b["summary"]}
                                 for b in after.blockers if b["id"] not in old_blockers]
    result["blockers_cleared"] = [{"id": b["id"], "summary": b["summary"]}
                                  for b in before.blockers if b["id"] not in new_blockers]
    return result


def _replaced(row: dict[str, str], by_id: dict[str, dict[str, str]],
              shown: dict[str, dict[str, str]]) -> dict[str, str] | None:
    """The nearest row this one stands in for that was decided or was in the last update."""
    while row["supersedes"]:
        row = by_id[row["supersedes"]]
        if row["decision"] or row["id"] in shown:
            return row
    return None


def drift(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Each re-planned task's original dates against its current ones, with every reason given."""
    rows = []
    for group in plan["groups"]:
        for task in group["tasks"]:
            changes = task.get("changes", [])
            if not changes:
                continue
            first = changes[0]
            slip = (date.fromisoformat(task["end"]) - date.fromisoformat(first["end_was"])).days
            rows.append({
                "id": task["id"], "name": task["name"], "group": group["name"],
                "baseline": {"start": first["start_was"], "end": first["end_was"]},
                "current": {"start": task["start"], "end": task["end"]},
                "slip_days": slip,
                "changes": [{"on": ch["on"], "reason": ch["reason"]} for ch in changes],
            })
    return rows


def task_changes(plan: dict[str, Any]) -> dict[str, list[dict[str, str]]]:
    """Each task's re-planning record, by task ID."""
    return {task["id"]: task.get("changes", []) for group in plan["groups"] for task in group["tasks"]}


def _latest_reason(before: dict[str, Any], after: dict[str, Any], task_id: str) -> str | None:
    """The reason recorded for a task's newest re-plan, if it was added after `before`."""
    old = task_changes(before).get(task_id, [])
    new = task_changes(after).get(task_id, [])
    return new[-1]["reason"] if len(new) > len(old) else None
