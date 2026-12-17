"""Work out each plan item's status from Linear issue states and the team's overrides.

The rules are in docs/data-contract.md, "How statuses are worked out".
"""

from __future__ import annotations

from typing import Any

from .model import Check

_IGNORED = ("canceled", "duplicate")


def resolve(plan: dict[str, Any], update: dict[str, Any], c: Check | None = None,
            where: str = "update") -> dict[str, dict[str, Any]]:
    """Return {item id: {"status", and "override" or "issues"}} for every sub-task, task,
    deliverable and milestone. Problems go to `c`, or raise if no Check is given."""
    own_check = c is None
    check = c or Check()
    states: dict[str, str] = update["issue_states"]
    overrides: dict[str, dict[str, str]] = update["overrides"]
    result: dict[str, dict[str, Any]] = {}

    def from_issues(item_id: str, issues: list[str], label: str) -> dict[str, Any]:
        if item_id in overrides:
            return {"status": overrides[item_id]["status"], "override": overrides[item_id]}
        unknown = [issue for issue in issues if issue not in states]
        if unknown:
            check.fail(f"{where}: {label} '{item_id}'",
                       f"has no Linear state for {', '.join(unknown)}: run tick first")
        live = [states[issue] for issue in issues if issue in states and states[issue] not in _IGNORED]
        if not issues:
            check.fail(f"{where}: {label} '{item_id}'",
                       "has no Linear issues, so the update needs an override for it")
        elif not unknown and not live:
            check.fail(f"{where}: {label} '{item_id}'",
                       "every issue is cancelled or a duplicate: set an override or change the plan")
        if live and all(state == "completed" for state in live):
            status = "completed"
        elif any(state in ("started", "completed") for state in live):
            status = "in_progress"
        else:
            status = "not_started"
        return {"status": status,
                "issues": [{"id": i, "state": states[i]} for i in issues if i in states]}

    for group in plan["groups"]:
        for task in group["tasks"]:
            sub_statuses = []
            for subtask in task["subtasks"]:
                resolved = from_issues(subtask["id"], subtask["issues"], "sub-task")
                result[subtask["id"]] = resolved
                sub_statuses.append(resolved["status"])
            if task["id"] in overrides:
                result[task["id"]] = {"status": overrides[task["id"]]["status"],
                                      "override": overrides[task["id"]]}
            elif not sub_statuses:
                check.fail(f"{where}: task '{task['id']}'",
                           "has no sub-tasks, so the update needs an override for it")
                result[task["id"]] = {"status": "not_started"}  # lets the check carry on; the problem stops any build
            else:
                result[task["id"]] = {"status": rollup(sub_statuses)}

    for deliverable in plan["deliverables"]:
        result[deliverable["id"]] = from_issues(deliverable["id"], deliverable["issues"], "deliverable")

    for milestone in plan["milestones"]:
        override = overrides.get(milestone["id"])
        result[milestone["id"]] = (
            {"status": override["status"], "override": override} if override else {"status": None}
        )

    if own_check:
        check.raise_if_any()
    return result


def rollup(statuses: list[str]) -> str:
    """A task is complete when every step is, blocked when any step is, not started while none has moved."""
    if all(status == "completed" for status in statuses):
        return "completed"
    if "blocked" in statuses:
        return "blocked"
    if all(status == "not_started" for status in statuses):
        return "not_started"
    return "in_progress"
