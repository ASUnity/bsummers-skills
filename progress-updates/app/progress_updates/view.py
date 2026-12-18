"""Shape a progress folder into the data one page renders.

The internal page shows the draft if there is one and keeps Linear links and override reasons.
The client page shows the latest published update only, and those fields are never added to it,
so they cannot leak through the page's embedded data.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Literal

from .folder import ProgressFolder
from .history import Snapshot, drift, moved
from .model import Check, DataError

Audience = Literal["internal", "client"]
_WEEKS_AHEAD = 4
_CHANGED_KEYS = ("completed", "started", "blocked", "unblocked", "went_back", "replanned", "added")


def build_view(folder: ProgressFolder, audience: Audience) -> dict[str, Any]:
    internal = audience == "internal"
    # The client page needs only published updates, so an unfinished draft never blocks it.
    folder.check(include_draft=internal)
    c = Check()
    project = folder.project()
    publications = folder.publications()
    draft = folder.draft() if internal else None
    if draft is None:
        if not publications:
            raise DataError(["there is no published update yet"])
        current = publications[-1][1]
    else:
        current = draft
    snapshots = [(pid, update, folder.snapshot(update, c)) for pid, update in publications]
    now = folder.snapshot(current, c)
    c.raise_if_any()
    previous, previous_as_of = _previous(snapshots, current)
    changed = _changed_ids(moved(previous, now)) if previous else set()

    as_of = date.fromisoformat(current["as_of"])
    start, end = date.fromisoformat(project["start"]), date.fromisoformat(project["end"])
    grid = _grid(start, end)
    workspace = project["linear_workspace_url"].rstrip("/")
    blockers = current["blockers"]
    tasks_by_id = {t["id"]: t for g in now.plan["groups"] for t in g["tasks"]}

    def source(item_id: str) -> dict[str, Any] | None:
        if not internal:
            return None
        resolved = now.statuses[item_id]
        if "override" in resolved:
            override = resolved["override"]
            return {"override": {"reason": override["reason"], "since": override["since"]}}
        if "issues" in resolved:
            return {"issues": [{"id": i["id"], "state": i["state"], "url": f"{workspace}/issue/{i['id']}"}
                               for i in resolved["issues"]]}
        return None

    def blocker_view(blocker: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": blocker["id"], "summary": blocker["summary"], "side": blocker["side"],
            "owner": blocker.get("owner"), "since": blocker.get("since"),
            "waiting_days": (as_of - date.fromisoformat(blocker["since"])).days if "since" in blocker else None,
            "holds_up": [tasks_by_id[t]["name"] for t in blocker.get("holds_up", [])],
            "why_it_matters": blocker.get("why_it_matters"),
            "deliverable": blocker.get("deliverable"),
        }

    waiting_on_client: dict[str, list[str]] = {}
    blockers_by_deliverable: dict[str, list[dict[str, Any]]] = {}
    for blocker in blockers:
        if blocker["side"] == "client":
            for task_id in blocker.get("holds_up", []):
                waiting_on_client.setdefault(task_id, []).append(blocker["summary"])
        if "deliverable" in blocker:
            blockers_by_deliverable.setdefault(blocker["deliverable"], []).append(blocker_view(blocker))

    groups = []
    for group in now.plan["groups"]:
        tasks = []
        for task in group["tasks"]:
            status = now.statuses[task["id"]]["status"]
            changes = task.get("changes", [])
            tasks.append({
                "id": task["id"], "name": task["name"], "summary": task.get("summary"),
                "start": task["start"], "end": task["end"],
                "status": status,
                "late": status != "completed" and date.fromisoformat(task["end"]) < as_of,
                "waiting_on_client": waiting_on_client.get(task["id"], []),
                "baseline": ({"start": changes[0]["start_was"], "end": changes[0]["end_was"]}
                             if changes else None),
                "changed": task["id"] in changed,
                "source": source(task["id"]),
                "subtasks": [{
                    "id": s["id"], "name": s["name"], "status": now.statuses[s["id"]]["status"],
                    "changed": s["id"] in changed, "source": source(s["id"]),
                } for s in task["subtasks"]],
            })
        groups.append({"id": group["id"], "name": group["name"], "summary": group.get("summary"), "tasks": tasks})

    deliverables = []
    # Undated deliverables ("no date agreed") come after every dated one.
    for item in sorted(now.plan["deliverables"], key=lambda d: (d["due"] is None, d["due"] or "")):
        status = now.statuses[item["id"]]["status"]
        deliverables.append({
            "id": item["id"], "name": item["name"], "from": item["from"], "owner": item.get("owner"),
            "due": item["due"], "when": item.get("when"), "status": status,
            "overdue": (status != "completed" and item["due"] is not None
                        and date.fromisoformat(item["due"]) < as_of),
            "task": tasks_by_id[item["task"]]["name"] if "task" in item else None,
            "blockers": blockers_by_deliverable.get(item["id"], []),
            "changed": item["id"] in changed, "source": source(item["id"]),
        })

    milestones = [{
        "id": m["id"], "name": m["name"], "detail": m.get("detail"), "date": m["date"],
        "when": m.get("when"), "status": now.statuses[m["id"]]["status"],
    } for m in sorted(now.plan["milestones"], key=lambda m: m["date"])]
    milestone_names = {m["id"]: m["name"] for m in milestones}
    milestone_dates = {m["id"]: m["date"] for m in milestones}
    decision_rows = {row["id"]: row for row in now.decisions}
    replaced_by = {row["supersedes"]: row["id"] for row in now.decisions if row["supersedes"]}

    def change(row: dict[str, str]) -> dict[str, Any] | None:
        """For a row that reverses an earlier decision: who asked, when, its cost, and whether it was late."""
        if not row["supersedes"]:
            return None
        reversed_row = decision_rows[row["supersedes"]]
        gate = reversed_row["locks_at"]
        return {
            "reverses": reversed_row["id"], "reversed_decision": reversed_row["decision"],
            "requested_by": row["requested_by"], "requested_on": row["requested_on"],
            "rework_days": float(row["rework_days"]) if row["rework_days"] else None,
            # Late: asked for after the gate where the reversed decision was fixed.
            "late": bool(gate) and row["requested_on"] > milestone_dates[gate],
            "late_gate": milestone_names[gate] if gate else None,
        }

    def decided_by_someone_else(row: dict[str, str]) -> bool:
        decided_by = row["decided_by"].strip()
        return bool(decided_by) and decided_by.casefold() != row["decision_owner"].strip().casefold()

    decisions = [{
        "id": row["id"], "status": row["status"], "title": row["title"],
        "decision_owner": row["decision_owner"],
        "consulted": [name.strip() for name in row["consulted"].split(";") if name.strip()],
        "needed_by": row["needed_by"] or None,
        "overdue": (row["status"] == "open" and bool(row["needed_by"])
                    and date.fromisoformat(row["needed_by"]) < as_of),
        "unlocks": row["unlocks"],
        "options": [o.strip() for o in row["options"].split(";") if o.strip()],
        "decision": row["decision"] or None, "decided_on": row["decided_on"] or None,
        "decided_by": row["decided_by"] or None,
        "decided_by_someone_else": decided_by_someone_else(row),
        "locks_at": milestone_names[row["locks_at"]] if row["locks_at"] else None,
        "reopen_if": row["reopen_if"] or None, "source": row["source"],
        "change": change(row),
        "replaced_by": replaced_by.get(row["id"]),
    } for row in now.decisions]
    changes = [found for row in now.decisions if (found := change(row))]
    decision_summary = {
        "made": sum(row["status"] in ("decided", "reopened") for row in now.decisions),
        "changed": len(changes),
        "late_changes": sum(ch["late"] for ch in changes),
        "rework_days": sum(ch["rework_days"] for ch in changes if ch["rework_days"] is not None),
        "rework_unknown": sum(ch["rework_days"] is None for ch in changes),
        "decided_by_someone_else": sum(decided_by_someone_else(row) for row in now.decisions),
    }

    history = [_history_entry(pid, update, snap, before)
               for (pid, update, snap), before in zip(snapshots, [None] + [s for _, _, s in snapshots])]
    history.reverse()
    if draft is not None:
        history.insert(0, _history_entry("draft", draft, now, previous))

    coming_up = _coming_up(as_of, groups, milestones, deliverables, decisions)
    view: dict[str, Any] = {
        "audience": audience,
        "project": {"name": project["name"], "client": project["client"],
                    "start": project["start"], "end": project["end"]},
        "update": {
            "state": current["state"], "as_of": current["as_of"],
            "generated_at": current["generated_at"], "published_at": current["published_at"],
            "compared_to": previous_as_of,
            "headline": current["headline"], "changes": current["changes"],
            # Weeks of the engagement, counted from its first day, as the client was told the length.
            "week": (as_of - start).days // 7 + 1, "weeks": (end - start).days // 7 + 1,
            "window_end": (date.fromisoformat(coming_up[-1]["start"]) + timedelta(days=6)).isoformat(),
        },
        "grid": grid,
        "groups": groups,
        "milestones": milestones,
        "deliverables": deliverables,
        "decisions": decisions,
        "decision_summary": decision_summary,
        "decision_owners": now.plan.get("decision_owners", []),  # optional: agreed at setup
        "blockers": [blocker_view(b) for b in blockers],
        "risks": current["risks"],
        "questions": [{"id": q["id"], "question": q["question"], "answer_owner": q.get("answer_owner"),
                       "unlocks": q.get("unlocks")} for q in current["questions"]],
        "coming_up": coming_up,
        "history": history,
        "drift": drift(now.plan),
    }
    if internal:
        view["project"]["linear_project_url"] = project["linear_project_url"]
    return view


def _previous(snapshots: list[tuple[str, dict[str, Any], Snapshot]],
              current: dict[str, Any]) -> tuple[Snapshot | None, str | None]:
    """The update this one is compared with, and its as-of date for "since <date>" wording."""
    compared = current["compared_to"]
    if compared is None:
        return None, None
    for pid, update, snap in snapshots:
        if pid == compared["id"]:
            return snap, update["as_of"]
    raise DataError([f"compared_to names {compared['id']}, which is not in updates/published"])


def _history_entry(pid: str, update: dict[str, Any], snap: Snapshot,
                   before: Snapshot | None) -> dict[str, Any]:
    return {"id": pid, "state": update["state"], "as_of": update["as_of"],
            "published_at": update["published_at"], "headline": update["headline"],
            "changes": update["changes"], "moved": moved(before, snap) if before else None}


def _changed_ids(changes: dict[str, list[dict[str, Any]]]) -> set[str]:
    return {item["id"] for key in _CHANGED_KEYS for item in changes[key]}


def _grid(start: date, end: date) -> dict[str, Any]:
    """Week columns from the Monday on or before the start, through the end date."""
    first = start - timedelta(days=start.weekday())
    weeks = []
    day = first
    while day <= end:
        weeks.append(day.isoformat())
        day += timedelta(days=7)
    last = date.fromisoformat(weeks[-1]) + timedelta(days=6)
    return {"start": first.isoformat(), "end": last.isoformat(), "weeks": weeks}


def _coming_up(as_of: date, groups: list[dict[str, Any]], milestones: list[dict[str, Any]],
               deliverables: list[dict[str, Any]], decisions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """What falls in each of the next four weeks, starting with this one."""
    monday = as_of - timedelta(days=as_of.weekday())
    weeks = []
    for offset in range(_WEEKS_AHEAD):
        first = monday + timedelta(days=7 * offset)
        last = first + timedelta(days=6)

        def inside(value: str | None, first: date = first, last: date = last) -> bool:
            return value is not None and first <= date.fromisoformat(value) <= last

        items: list[dict[str, Any]] = []
        for m in milestones:
            if inside(m["date"]) and m["status"] != "completed":
                items.append({"kind": "milestone", "date": m["date"], "when": m["when"],
                              "text": m["name"], "detail": m["detail"]})
        for d in deliverables:
            if inside(d["due"]) and d["status"] != "completed":
                items.append({"kind": "deliverable", "side": d["from"], "date": d["due"],
                              "when": d["when"], "text": d["name"], "owner": d["owner"]})
        for row in decisions:
            if row["status"] == "open" and inside(row["needed_by"]):
                items.append({"kind": "decision", "side": "client", "date": row["needed_by"],
                              "text": row["title"], "owner": row["decision_owner"]})
        for group in groups:
            for task in group["tasks"]:
                if inside(task["start"]) and task["status"] == "not_started":
                    items.append({"kind": "task_starts", "date": task["start"], "text": task["name"]})
                if inside(task["end"]) and task["status"] != "completed":
                    items.append({"kind": "task_ends", "date": task["end"], "text": task["name"]})
        items.sort(key=lambda item: item["date"])
        weeks.append({"start": first.isoformat(), "items": items})
    return weeks
