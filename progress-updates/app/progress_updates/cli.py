"""The `progress-updates` command. Every step reads and writes one project's progress folder."""

from __future__ import annotations

import argparse
import io
import json
import sys
import tempfile
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from .build import write_pages, write_pdf, write_preview
from .folder import ProgressFolder
from .history import moved
from .model import Check, DataError, check_overrides, check_records, named_ddrs, plan_ids, read_json


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="progress-updates", description=__doc__)
    steps = parser.add_subparsers(dest="step", required=True)

    def step(name: str, help_text: str) -> argparse.ArgumentParser:
        sub = steps.add_parser(name, help=help_text)
        sub.add_argument("folder", type=Path, help="the project's progress folder, e.g. docs/progress")
        return sub

    step("check", "check every file in the folder against the data contract")
    start = step("start", "begin this week's draft from the last published update")
    start.add_argument("--as-of", required=True, type=date.fromisoformat,
                       help="the date the update describes, YYYY-MM-DD")
    tick = step("tick", "record this week's Linear issue states in the draft")
    tick.add_argument("states", type=Path,
                      help='JSON file of {"UA-12": "completed", ...}; "deleted" for an issue Linear no longer has')
    records = step("records", "snapshot the client decision and key dates registers into the draft")
    cdr = records.add_mutually_exclusive_group()
    cdr.add_argument("--cdr", type=Path, metavar="PATH",
                     help="the client decision register, docs/cdr/register.csv")
    cdr.add_argument("--no-cdr", action="store_true",
                     help="the project has no client decision register; needed if the draft holds rows from one")
    key_dates = records.add_mutually_exclusive_group()
    key_dates.add_argument("--key-dates", type=Path, metavar="PATH",
                           help="the key dates register, docs/cdr/key_dates.csv")
    key_dates.add_argument("--no-key-dates", action="store_true",
                           help="the project has no key dates register; needed if the draft holds rows from one")
    ddr = records.add_mutually_exclusive_group()
    ddr.add_argument("--ddr", type=Path, metavar="PATH",
                     help="the DDR register, docs/ddr/register.csv; needed when a CDR names DDRs")
    ddr.add_argument("--no-ddr", action="store_true",
                     help="the project keeps no DDR register, so the page shows build state as not tracked")
    step("moved", "print what moved in the draft since the last published update, as JSON")
    build = step("build", "write the client page and the brief (once published) and the internal page")
    build.add_argument("--out", type=Path, help="output folder (default: a temporary folder)")
    build.add_argument("--fonts", type=Path, required=True, help="the Unity brand pack's fonts folder (UA Saans and UA Saans Mono)")
    build.add_argument("--preview", action="store_true",
                       help="write the client page and the brief as the draft would publish them; nothing is published")
    build.add_argument("--pdf", action="store_true", help="also save the client page and the brief as PDFs, using Chrome or Edge")
    step("publish", "freeze the draft as this week's published update")

    args = parser.parse_args(argv)
    # Windows pipes default to an old code page, which cannot write every character in a register.
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    folder = ProgressFolder(args.folder)
    now = datetime.now(UTC)
    try:
        if args.step == "check":
            folder.check()
            print("The progress folder matches the data contract.")
            unnamed = folder.unnamed_owners()
            if unnamed:
                print("Named only as an organisation; put a person's name to each when it is known:")
                print("\n".join(f"  {line}" for line in unnamed))
            _print_to_confirm(folder, now)
        elif args.step == "start":
            folder.start(args.as_of, now)
            print("Started updates/draft.json. Fill in this week's statuses, headline and changes.")
        elif args.step == "tick":
            states = read_json(args.states, str(args.states))
            if not isinstance(states, dict):
                raise DataError([f"{args.states}: must hold one JSON object"])
            for note in folder.tick(states, now):
                print(note)
            print("Recorded this week's Linear states.")
        elif args.step == "records":
            snapshot = folder.records(args.cdr, args.key_dates, args.ddr, now, no_cdr=args.no_cdr,
                                      no_key_dates=args.no_key_dates, no_ddr=args.no_ddr)
            print(f"Recorded {len(snapshot['cdrs'])} client decision rows and {len(snapshot['key_dates'])} key dates.")
            lost = sorted(named_ddrs(snapshot["cdrs"]) - set(snapshot["ddr_built"] or ())) if not args.no_ddr else []
            if lost:
                print(f"Not in the DDR register, so their decisions show no build state: {', '.join(lost)}")
        elif args.step == "moved":
            changes = moved_in_draft(folder)
            print("This is the first update, so there is nothing to compare it with." if changes is None
                  else json.dumps(changes, indent=2, ensure_ascii=False))
        elif args.step == "build":
            folder.check(include_draft=False)
            out = args.out or Path(tempfile.gettempdir()) / "progress-updates" / folder.project()["id"]
            written, problems = (write_preview(folder, out, args.fonts, now), []) if args.preview else write_pages(folder, out, args.fonts)
            if args.preview:
                _print_to_confirm(folder, now)
            for page in list(written) if args.pdf else []:
                if not page.stem.endswith("-internal"):
                    try:
                        written.append(write_pdf(page))
                    except DataError as error:
                        problems += error.problems
            for path in written:
                print(path)
            for problem in problems:
                print(problem, file=sys.stderr)
            return 1 if problems else 0
        elif args.step == "publish":
            publication_id = folder.publish(now)
            print(f"Published updates/published/{publication_id}.json")
    except DataError as error:
        for problem in error.problems:
            print(problem, file=sys.stderr)
        return 1
    except (FileExistsError, FileNotFoundError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


def _print_to_confirm(folder: ProgressFolder, now: datetime) -> None:
    notes = folder.to_confirm(now.astimezone().date())
    if notes:
        print("Confirm with the person running this before it is published:")
        print("\n".join(f"  {note}" for note in notes))


def moved_in_draft(folder: ProgressFolder) -> dict[str, list[dict[str, Any]]] | None:
    """What moved in the draft since the last publication, or None before the first publication.

    It runs mid-week, before the headline is written, so it checks only that the folder, the plan, the
    draft's statuses and its register snapshot are sound, not the whole draft.
    """
    folder.check(include_draft=False)
    plan = folder.checked_plan()
    draft = folder.draft()
    if draft is None:
        raise FileNotFoundError("there is no updates/draft.json: run `start` first")
    publications = folder.publications()
    if not publications:
        return None
    c = Check()
    check_overrides(draft.get("overrides"), plan_ids(plan), c, "updates/draft.json.overrides")
    check_records(draft.get("records"), c, "updates/draft.json.records")
    c.raise_if_any()
    return moved(folder.snapshot(publications[-1][1]), folder.snapshot(draft))


if __name__ == "__main__":
    raise SystemExit(main())
