"""Claude Code hooks that keep a project's decision records on main, silently unless something fails.

The plugin's hooks/hooks.json runs these in every project:
    UserPromptSubmit    sync_records.py prompt
    Stop                sync_records.py stop
A project opts in with docs/agents/records.json on origin/main, naming its record paths, register and ADR folder; other folders are left alone.
Records refresh at the start of each turn and push in one commit at its end. Only your own changes reach main: a new register row is
appended, a changed row or file replaces main's only while main still holds the copy you started from, and a row or ADR is deleted only
when an accepted record names it in supersedes. A record main has dropped is dropped here too, never pushed back.
Each reads the hook's JSON on stdin. A failed refresh tells the agent and lets the prompt through. A failed push never stops the turn:
it is shown to the user once, stays silent while the same failure repeats, and is passed to the agent once at the next prompt.
"""

import csv
import io
import json
import subprocess
import sys
from pathlib import Path

from check_records import adr_files, front_matter, ids

CONFIG = "docs/agents/records.json"
HELP = Path(__file__).resolve().parents[1] / "SKILL.md"
CHECK = Path(__file__).with_name("check_records.py")
# The last failed push, kept beside the copies the hook gave this checkout, so a repeat is not reported again
STOP_FAILURE = "stop-failure.json"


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


def committed(root: Path, rel: Path) -> bytes | None:
    """A record file as the branch last shared it with main, at their merge-base, or None when it had none there.

    A row the branch changed and committed differs from this copy, so it still counts as your change.
    """
    shared = git(root, "merge-base", "HEAD", "origin/main")
    if not git(root, "ls-tree", "--name-only", shared, "--", rel.as_posix()):
        return None
    result = subprocess.run(["git", "show", f"{shared}:{rel.as_posix()}"], cwd=root, capture_output=True)
    if result.returncode:
        raise SyncError(f"git show {shared}:{rel.as_posix()} failed in {root}:\n{result.stderr.decode('utf-8', 'replace').strip()}")
    return result.stdout.replace(b"\r\n", b"\n")


def parse(text: bytes) -> tuple[list[str], dict[str, list[str]]]:
    """The register's header and its rows by id; an id held twice stops the sync."""
    records = [cells for cells in csv.reader(io.StringIO(text.decode("utf-8"))) if cells]
    by_id: dict[str, list[str]] = {}
    for cells in records[1:]:
        if cells[0] in by_id:
            raise SyncError(f"the register holds {cells[0]} twice.")
        by_id[cells[0]] = cells
    return records[0], by_id


def unparse(header: list[str], by_id: dict[str, list[str]]) -> bytes:
    """The register written back the way the format requires: every field quoted, one row per line."""
    out = io.StringIO()
    csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\n").writerows([header, *by_id.values()])
    return out.getvalue().encode("utf-8")


def replaced(root: Path, config: dict) -> set[str]:
    """The ids your accepted records name in supersedes: the only records you may delete from main."""
    cells = []
    register = read(root / config["register"])
    if register is not None:
        cells += [row["supersedes"] for row in csv.DictReader(io.StringIO(register.decode("utf-8"))) if row["status"] == "accepted"]
    for path in adr_files(root / config["adrs"]).values():
        try:
            meta = front_matter(path)
        except ValueError as error:
            raise SyncError(f"{path.name}: the front matter has no closing --- line.") from error
        if meta.get("status") == "accepted":
            cells.append(meta.get("supersedes", ""))
    return {record for cell in cells for record in ids(cell)}


def merge_register(local: bytes, shared: bytes | None, given: bytes | None, main: bytes | None, gone: set[str]) -> tuple[bytes | None, list[str]]:
    """Main's register with your new rows appended, changed rows applied and replaced rows deleted, and the ids main changed under you."""
    if main is None:
        return local, []
    mine = parse(local)[1]
    # The copies you may have started from: where the branch last met main, and the hook's last refresh.
    started = [parse(copy)[1] for copy in (shared, given) if copy is not None]
    header, theirs = parse(main)
    if unparse(header, theirs) != main:
        raise SyncError("the register on main does not quote every field one row per line, so rows cannot be merged into it.")
    merged = dict(theirs)
    clashes = []
    for row_id, cells in mine.items():
        before = [rows.get(row_id) for rows in started]
        if row_id not in theirs:
            if not any(before):
                merged[row_id] = cells
            elif cells not in before:
                clashes.append(row_id)
            # Otherwise main deleted the row and you left it alone, so it stays deleted.
            continue
        if cells == theirs[row_id] or cells in before:
            continue
        if theirs[row_id] in before:
            merged[row_id] = cells
        else:
            clashes.append(row_id)
    for row_id in sorted(gone & (theirs.keys() - mine.keys())):
        if theirs[row_id] in [rows.get(row_id) for rows in started]:
            del merged[row_id]
        else:
            clashes.append(row_id)
    return unparse(header, merged), clashes


def merge_file(rel: Path, local: bytes | None, shared: bytes | None, given: bytes | None, main: bytes | None) -> tuple[bytes | None, list[str]]:
    """Your copy of a whole record file, None when you deleted it, if you changed it and main still holds the copy you started from."""
    before = [copy for copy in (shared, given) if copy is not None]
    if local in before:
        return main, []
    if main in before or (main is None and not before):
        return local, []
    return main, [rel.as_posix()]


def merged(root: Path, sync: Path, base: Path, rel: Path, config: dict, gone: set[str]) -> tuple[bytes | None, list[str]]:
    """What main should hold for one record file once your changes are in, None for no file, and anything main changed under you."""
    local, main = read(root / rel), read(sync / rel)
    replaced_adr = rel.parent == Path(config["adrs"]) and f"ADR-{rel.name[:4]}" in gone
    # A missing file is your change only when it is an ADR you replaced.
    if local == main or (local is None and not replaced_adr):
        return main, []
    shared, given = committed(root, rel), read(base / rel)
    if rel.as_posix() == config["register"]:
        return merge_register(local, shared, given, main, gone)
    return merge_file(rel, local, shared, given, main)


def refresh(root: Path, sync: Path, base: Path, config: dict) -> None:
    """Bring every record file you have not changed to main's version in the working copy, and keep it as the copy you were given."""
    gone = replaced(root, config)
    for rel in sorted({file for checkout in (root, sync, base) for file in record_files(checkout, config["paths"])}):
        main = read(sync / rel)
        result, clashes = merged(root, sync, base, rel, config, gone)
        # A file holding changes main lacks waits for the push.
        if clashes or result != main:
            continue
        for target in (root / rel, base / rel):
            if main is None:
                target.unlink(missing_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((sync / rel).read_bytes())


def ensure_sync(root: Path, sync: Path) -> None:
    if not sync.exists():
        git(root, "worktree", "add", "--detach", str(sync), "origin/main")
    git_dir = Path(git(sync, "rev-parse", "--absolute-git-dir"))
    if (git_dir / "rebase-merge").exists():
        raise SyncError(f"an earlier version of this hook left an unfinished rebase in {sync}.")
    # Only this hook uses the sync checkout and it is force-reset next, so a lock here was left by a killed run.
    (git_dir / "index.lock").unlink(missing_ok=True)


def discard(sync: Path, paths: list[str]) -> None:
    git(sync, "checkout", "-f", "HEAD")
    git(sync, "clean", "-fdq", "--", *paths)


def pull(root: Path, sync: Path, base: Path, config: dict) -> None:
    """Bring the sync checkout to origin/main and refresh every record file that holds no change of yours."""
    ensure_sync(root, sync)
    git(sync, "checkout", "--detach", "-f", "origin/main")
    refresh(root, sync, base, config)


def push(root: Path, sync: Path, base: Path, config: dict) -> None:
    """Merge your record changes into main in one commit; a push refused because main moved is merged again once."""
    ensure_sync(root, sync)
    gone = replaced(root, config)
    for attempt in (1, 2):
        changed, clashes = [], []
        files = sorted(set(record_files(root, config["paths"])) | set(record_files(sync, config["paths"])))
        for rel in files:
            result, found = merged(root, sync, base, rel, config, gone)
            clashes += found
            if result == read(sync / rel):
                continue
            changed.append(rel)
            if result is None:
                (sync / rel).unlink()
                continue
            (sync / rel).parent.mkdir(parents=True, exist_ok=True)
            (sync / rel).write_bytes(result)
        if clashes:
            discard(sync, config["paths"])
            raise SyncError(f"main changed {', '.join(clashes)} after you started from it, so nothing was pushed.")
        # A turn that changed no records needs no commit or push.
        if not changed:
            return
        check = subprocess.run([sys.executable, str(CHECK), config["register"], config["adrs"]], cwd=sync, capture_output=True, text=True)
        if check.returncode:
            discard(sync, config["paths"])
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
            git(sync, "checkout", "--detach", "-f", "origin/main")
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
        if event == "prompt":
            tell_agent_of_stop_failure(base)
            git(root, "fetch", "origin", "main")
        config = load_config(root)
        if event == "prompt":
            pull(root, sync, base, config)
        elif event == "stop":
            push(root, sync, base, config)
            # A push that works clears the last failure, so a later one is reported afresh
            (base / STOP_FAILURE).unlink(missing_ok=True)
        else:
            raise SyncError(f"unknown hook event {event}: use prompt or stop.")
    except SyncError as error:
        fail(event, error, base)


if __name__ == "__main__":
    main()
