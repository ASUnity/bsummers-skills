"""Claude Code hooks that keep a project's decision records on main, silently unless something fails.

The plugin's hooks/hooks.json runs these in every project:
    UserPromptSubmit    sync_records.py prompt
    Stop                sync_records.py stop
A project opts in with docs/agents/records.json on origin/main, naming its record paths, register and ADR folder; other folders are left alone.
Records refresh at the start of each turn and push in one commit at its end. Only your own changes reach main: a new register row is
appended, a changed row or file replaces main's only while main still holds the copy you started from, and a row or ADR is deleted only
when an accepted record names it in supersedes. A record main has deleted is deleted here too, never pushed back; main's history tells it
from a new one.
Each reads the hook's JSON on stdin. A failed refresh tells the agent and lets the prompt through. A failed push never stops the turn:
it is shown to the user once, stays silent while the same failure repeats, and is passed to the agent once at the next prompt.
"""

import csv
import io
import json
import sqlite3
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TypeVar

from check_records import front_matter, ids

CONFIG = "docs/agents/records.json"
HELP = Path(__file__).resolve().parents[1] / "SKILL.md"
CHECK = Path(__file__).with_name("check_records.py")
# The last failed push, kept beside the copies the hook gave this checkout, so a repeat is not reported again
STOP_FAILURE = "stop-failure.json"
# The branch and commit this checkout was on at the last refresh, kept beside the same copies
REFRESHED_AT = "refreshed-at"
# Within the 60 seconds hooks.json allows the prompt hook
LOCK_WAIT_SECONDS = 30

Record = TypeVar("Record", bytes, list[str])
Copies = tuple[Record | None, Record | None, Record | None, Record | None]


class SyncError(Exception):
    pass


def git(cwd: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise SyncError(f"git {' '.join(args)} failed in {cwd}:\n{result.stderr.strip()}")
    return result.stdout.strip()


def opted_in(cwd: Path) -> bool:
    """True only in a git repository whose origin/main holds the records config."""
    return subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"origin/main:{CONFIG}"], cwd=cwd, capture_output=True).returncode == 0


def roots(start: Path) -> tuple[Path, Path, Path]:
    """The checkout the hook runs in, the one sync checkout in the shared .git folder, and this checkout's copies of what the hook last gave it."""
    common = Path(git(start, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    root = Path(git(start, "rev-parse", "--show-toplevel"))
    base = Path(git(start, "rev-parse", "--absolute-git-dir")) / "records-base"
    return root, common / "records-sync", base


def load_config(root: Path) -> dict:
    return json.loads(git(root, "show", f"origin/main:{CONFIG}"))


def record_files(base: Path, paths: list[str]) -> list[Path]:
    """Every file under the record paths in one checkout, relative to it."""
    found = []
    for p in paths:
        target = base / p
        if target.is_dir():
            found += [f.relative_to(base) for f in target.rglob("*") if f.is_file()]
        elif target.is_file():
            found.append(Path(p))
    return found


def read(path: Path) -> bytes | None:
    """A file's bytes with Windows line endings made plain, or None when there is no such file."""
    return path.read_bytes().replace(b"\r\n", b"\n") if path.is_file() else None


def committed(root: Path, commit: str, rel: Path) -> bytes | None:
    """A record file as one commit holds it, or None when it has none there."""
    if not git(root, "ls-tree", "--name-only", commit, "--", rel.as_posix()):
        return None
    result = subprocess.run(["git", "show", f"{commit}:{rel.as_posix()}"], cwd=root, capture_output=True)
    if result.returncode:
        raise SyncError(f"git show {commit}:{rel.as_posix()} failed in {root}:\n{result.stderr.decode('utf-8', 'replace').strip()}")
    return result.stdout.replace(b"\r\n", b"\n")


def blob_id(root: Path, text: bytes) -> str:
    """The name git gives this content, whatever the line endings of the file it came from."""
    result = subprocess.run(["git", "hash-object", "--stdin"], cwd=root, input=text, capture_output=True)
    if result.returncode:
        raise SyncError(f"git hash-object failed in {root}:\n{result.stderr.decode('utf-8', 'replace').strip()}")
    return result.stdout.decode("ascii").strip()


def turn_start(root: Path, base: Path) -> str | None:
    """The commit this branch was on at the last refresh, or None when the checkout has moved to another line of work since."""
    path = base / REFRESHED_AT
    if not path.is_file():
        return None
    branch, commit = path.read_text(encoding="utf-8").split()
    grown = subprocess.run(["git", "merge-base", "--is-ancestor", commit, "HEAD"], cwd=root, capture_output=True).returncode == 0
    return commit if grown and branch == git(root, "rev-parse", "--abbrev-ref", "HEAD") else None


def parse(text: bytes) -> tuple[list[str], dict[str, list[str]]]:
    """The register's header and its rows by id; an id held twice or a row of the wrong length stops the sync."""
    records = [cells for cells in csv.reader(io.StringIO(text.decode("utf-8"))) if cells]
    if not records:
        raise SyncError("the register is empty.")
    by_id: dict[str, list[str]] = {}
    for cells in records[1:]:
        if cells[0] in by_id:
            raise SyncError(f"the register holds {cells[0]} twice.")
        if len(cells) != len(records[0]):
            raise SyncError(f"{cells[0]} has {len(cells)} cells in the register, where the header has {len(records[0])}.")
        by_id[cells[0]] = cells
    return records[0], by_id


def unparse(*rows: list[str]) -> bytes:
    """Register rows written the way the format requires: every field quoted, one row per line."""
    out = io.StringIO()
    csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\n").writerows(rows)
    return out.getvalue().encode("utf-8")


def settle(
    mine: Record | None, theirs: Record | None, copies: Copies, moved: bool, deleted: bool, held: Callable[[Record | None], bool]
) -> tuple[Record | None, bool]:
    """What main should hold for one row or file, None for nothing, and whether you must settle it with main first.

    `copies` is the record at the merge-base with main, at the last refresh, at the branch's commit then, and at HEAD.
    `moved` says the checkout changed to another line of work since that refresh. `deleted` says a missing record is
    your change. `held` asks main's history whether it ever held this text, or the record at all when given None.
    """
    shared, given, start, head = copies
    started_from_theirs = theirs is not None and theirs in (shared, given)
    if mine == theirs:
        return theirs, False
    if mine is None:
        if not deleted:
            return theirs, False
        return (None, False) if started_from_theirs else (theirs, True)
    if mine == given or (moved and mine == shared):
        return theirs, False
    if theirs is None:
        if not held(None):
            return mine, False
        # Main deleted it. A branch you moved to may carry an old copy; any other copy here is one you put back or edited.
        return None, not (moved and held(mine))
    if mine == head == start and held(mine):
        # An older text of main's: carried by a branch you moved to, or put back here by you or by git, which looks the same.
        return theirs, not moved
    return (mine, False) if started_from_theirs else (theirs, True)


def merge_register(root: Path, rel: Path, local: bytes, main: bytes, copies: Copies, moved: bool, gone: set[str]) -> tuple[bytes, list[str]]:
    """Main's register with your row changes in, and the ids you must settle with main first."""
    header, theirs = parse(main)
    if unparse(header, *theirs.values()) != main:
        raise SyncError("the register on main does not quote every field one row per line, so rows cannot be merged into it.")
    mine = parse(local)[1]
    tables = [parse(copy)[1] if copy is not None else {} for copy in copies]
    merged, clashes = [], []
    for row_id in [*theirs, *(new for new in mine if new not in theirs)]:

        def held(cells: list[str] | None, row_id: str = row_id) -> bool:
            text = f'"{row_id}","' if cells is None else unparse(cells).decode("utf-8")
            return bool(git(root, "log", "-1", "--format=%h", "--full-history", f"-S\n{text}", "origin/main", "--", rel.as_posix()))

        shared, given, start, head = (table.get(row_id) for table in tables)
        cells, clash = settle(mine.get(row_id), theirs.get(row_id), (shared, given, start, head), moved, row_id in gone, held)
        if cells is not None:
            merged.append(cells)
        if clash:
            clashes.append(row_id)
    return unparse(header, *merged), clashes


def merge(root: Path, sync: Path, base: Path, rel: Path, config: dict, start: str | None, gone: set[str]) -> tuple[bytes | None, list[str]]:
    """What main should hold for one record file once your changes are in, None for no file, and anything to settle with main first."""
    local, main = read(root / rel), read(sync / rel)
    if local == main:
        return main, []
    moved = start is None
    shared = committed(root, git(root, "merge-base", "HEAD", "origin/main"), rel)
    given, head = read(base / rel), committed(root, "HEAD", rel)
    at_start = head if start is None else committed(root, start, rel)
    if rel.as_posix() == config["register"] and local is not None and main is not None:
        # A register that has held changes since before its first refresh was never given, so its rows started from the merge-base.
        return merge_register(root, rel, local, main, (shared, shared if given is None else given, at_start, head), moved, gone)

    def held(text: bytes | None) -> bool:
        history = git(root, "log", "--format=%h", "--full-history", "--raw", "--no-abbrev", "origin/main", "--", rel.as_posix())
        return bool(history) if text is None else blob_id(root, text) in history

    replaced_adr = rel.parent == Path(config["adrs"]) and f"ADR-{rel.name[:4]}" in gone
    result, clash = settle(local, main, (shared, given, at_start, head), moved, replaced_adr, held)
    return result, [rel.as_posix()] if clash else []


def replaced(results: dict[Path, tuple[bytes | None, list[str]]], config: dict) -> set[str]:
    """The ids that accepted records name in supersedes, read from what main is about to hold."""
    named = set()
    for rel, (text, _) in results.items():
        if text is None:
            continue
        if rel.as_posix() == config["register"]:
            header, rows = parse(text)
            for cells in rows.values():
                row = dict(zip(header, cells, strict=True))
                if row["status"] == "accepted":
                    named.update(ids(row["supersedes"]))
        elif rel.parent == Path(config["adrs"]) and rel.suffix == ".md":
            meta = front_matter(rel.name, text.decode("utf-8"))
            if meta.get("status") == "accepted":
                named.update(ids(meta.get("supersedes", "")))
    return named


def plan(root: Path, sync: Path, base: Path, config: dict) -> dict[Path, tuple[bytes | None, list[str]]]:
    """What main should hold for every record file, with deletions allowed only by records that will be on main themselves."""
    on_main = set(record_files(sync, config["paths"]))
    # Ignored files main lacks, such as the lock a spreadsheet leaves beside the register, are no records.
    listed = git(root, "-c", "core.quotepath=off", "ls-files", "-o", "-i", "--exclude-standard", "--", *config["paths"])
    ignored = {Path(line) for line in listed.splitlines()} - on_main
    files = sorted(on_main.union(record_files(root, config["paths"]), record_files(base, config["paths"])) - ignored)
    start = turn_start(root, base)
    gone = replaced({rel: merge(root, sync, base, rel, config, start, set()) for rel in files}, config)
    return {rel: merge(root, sync, base, rel, config, start, gone) for rel in files}


def refresh(root: Path, sync: Path, base: Path, config: dict) -> None:
    """Bring every record file you have not changed to main's version in the working copy, and keep it as the copy you were given."""
    for rel, (result, clashes) in plan(root, sync, base, config).items():
        main = read(sync / rel)
        # A file holding changes main lacks waits for the push.
        if clashes or result != main:
            continue
        for target in (root / rel, base / rel):
            if main is None:
                target.unlink(missing_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((sync / rel).read_bytes())
    base.mkdir(parents=True, exist_ok=True)
    (base / REFRESHED_AT).write_text(f"{git(root, 'rev-parse', '--abbrev-ref', 'HEAD')} {git(root, 'rev-parse', 'HEAD')}", encoding="utf-8")


@contextmanager
def only_session(sync: Path) -> Iterator[None]:
    """Hold the sync checkout, which every linked worktree shares, so two sessions never write it at once.

    An empty SQLite file is the lock: the operating system frees it when its holder ends, however it ends.
    """
    lock = sqlite3.connect(sync.with_name("records-sync.lock"), timeout=LOCK_WAIT_SECONDS, isolation_level=None)
    try:
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as error:
            raise SyncError(f"another session is syncing this project's records ({error}).") from error
        yield
    finally:
        lock.close()


def reset(sync: Path, paths: list[str]) -> None:
    """Make the sync checkout exactly origin/main, whatever an earlier run left in it."""
    git(sync, "checkout", "--detach", "-f", "origin/main")
    git(sync, "clean", "-fdxq", "--", *paths)


def ensure_sync(root: Path, sync: Path, paths: list[str]) -> None:
    if not (sync / ".git").exists():
        git(root, "worktree", "add", "--detach", "-f", str(sync), "origin/main")
    git_dir = Path(git(sync, "rev-parse", "--absolute-git-dir"))
    if (git_dir / "rebase-merge").exists():
        raise SyncError(f"an earlier version of this hook left an unfinished rebase in {sync}.")
    # Only this hook uses the sync checkout, one session at a time, so a lock here was left by a killed run.
    (git_dir / "index.lock").unlink(missing_ok=True)
    reset(sync, paths)


def push(root: Path, sync: Path, base: Path, config: dict) -> None:
    """Merge your record changes into main in one commit; a push refused because main moved is merged again once."""
    for attempt in (1, 2):
        results = plan(root, sync, base, config)
        clashes = [name for _, names in results.values() for name in names]
        if clashes:
            raise SyncError(f"main has changed or deleted {', '.join(clashes)} since the copy here, so nothing was pushed.")
        changed = [rel for rel, (result, _) in results.items() if result != read(sync / rel)]
        # A turn that changed no records needs no commit or push.
        if not changed:
            return
        for rel in changed:
            result = results[rel][0]
            if result is None:
                (sync / rel).unlink()
                continue
            (sync / rel).parent.mkdir(parents=True, exist_ok=True)
            (sync / rel).write_bytes(result)
        check = subprocess.run([sys.executable, str(CHECK), config["register"], config["adrs"]], cwd=sync, capture_output=True, text=True)
        if check.returncode:
            raise SyncError(f"the records check failed, so nothing was pushed:\n{check.stdout}{check.stderr}".strip())
        git(sync, "add", "-A", "--", *[str(f) for f in changed])
        git(sync, "commit", "-m", "Records: " + ", ".join(f.as_posix() for f in changed))
        try:
            git(sync, "push", "origin", "HEAD:main")
            break
        except SyncError:
            if attempt == 2:
                raise
            # Someone pushed first: start again from their main.
            git(sync, "fetch", "origin", "main")
            reset(sync, config["paths"])
    refresh(root, sync, base, config)


def tell_agent_of_stop_failure(base: Path) -> None:
    """Pass a failed push to the agent once, at the first prompt after it, as context that does not block the prompt."""
    path = base / STOP_FAILURE
    if not path.is_file():
        return
    stored = json.loads(path.read_text(encoding="utf-8"))
    if stored["told_agent"]:
        return
    print(stored["message"] + "\nThe user has already seen this. If a record you wrote caused it, fix that record; otherwise leave it to the user.")
    path.write_text(json.dumps({**stored, "told_agent": True}), encoding="utf-8")


def fail(event: str, error: Exception, base: Path | None) -> None:
    message = f'Decision-record sync failed ({event}): {error}\nWhat to do: {HELP}, section "Keep the records on main".'
    if event == "prompt":
        # A prompt hook's stdout on exit 0 reaches the agent as context and lets the user's prompt through.
        print(message + "\nThe user's prompt was not blocked. Tell the user, investigate the cause, and edit no record until the sync works.")
        sys.exit(0)
    if event != "stop":
        # An unknown event is a wiring mistake in hooks.json, so it stops loudly
        print(message, file=sys.stderr)
        sys.exit(2)
    # A Stop hook exiting 2 makes the agent reply, and its reply ends the turn again, so a failure the agent cannot fix loops
    if base is not None:
        path = base / STOP_FAILURE
        if path.is_file() and json.loads(path.read_text(encoding="utf-8"))["message"] == message:
            sys.exit(0)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"message": message, "told_agent": False}), encoding="utf-8")
    # A systemMessage on exit 0 is shown to the user and lets the turn end
    print(json.dumps({"systemMessage": message}))
    sys.exit(0)


def main() -> None:
    event = sys.argv[1]
    call = json.load(sys.stdin)
    if not opted_in(Path(call["cwd"])):
        return
    base = None
    try:
        root, sync, base = roots(Path(call["cwd"]))
        local_config = root / CONFIG
        if local_config.is_file() and json.loads(local_config.read_text(encoding="utf-8")).get("enabled", True) is False:
            return
        if event not in ("prompt", "stop"):
            raise SyncError(f"unknown hook event {event}: use prompt or stop.")
        if event == "prompt":
            tell_agent_of_stop_failure(base)
        with only_session(sync):
            if event == "prompt":
                git(root, "fetch", "origin", "main")
            config = load_config(root)
            if git(root, "ls-files", "-u", "--", *config["paths"]):
                raise SyncError("a git merge in this checkout has left records in conflict. Settle and commit it, and the sync runs at the next turn.")
            ensure_sync(root, sync, config["paths"])
            if event == "prompt":
                refresh(root, sync, base, config)
                return
            push(root, sync, base, config)
        # A push that works clears the last failure, so a later one is reported afresh
        (base / STOP_FAILURE).unlink(missing_ok=True)
    except SyncError as error:
        fail(event, error, base)
    except (OSError, ValueError, KeyError, csv.Error, sqlite3.Error) as error:
        fail(event, SyncError(f"a record or {CONFIG} cannot be read or written: {error!r}"), base)


if __name__ == "__main__":
    main()
