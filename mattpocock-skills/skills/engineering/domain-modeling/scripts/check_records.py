"""Validate a project's decision records: the DDR register and the ADRs' front matter.

The sync hook runs it before a record edit is pushed to main, so a malformed row never reaches anyone else.
By hand, from the project root:

    python check_records.py docs/ddr/register.csv docs/adr
"""

import csv
import json
import re
import sys
from pathlib import Path

TAXONOMY = json.loads((Path(__file__).resolve().parents[1] / "taxonomy.json").read_text(encoding="utf-8"))
AREA_OF = {sub: area for area, spec in TAXONOMY.items() for sub in spec["sub_areas"]}

# Decisions dated from here must name their alternatives; earlier rows were kept as written
NEW_ROWS_FROM = "2026-10-17"

COLUMNS = [
    "id",
    "status",
    "layer",
    "area",
    "sub_area",
    "project_taxonomy",
    "priority",
    "risk",
    "built_prototype",
    "built_production",
    "decided",
    "statement",
    "why",
    "alternatives",
    "tracker_issue",
    "settled_by",
    "supersedes",
    "superseded_by",
    "adrs",
]

BUILT = ["yes", "partial", "no"]
UNDECIDED = {"proposed", "in-research", "deferred"}
TAGS = {"area", "sub_area"}

ID = r"D\d+"
ADR_ID = r"ADR-\d{4}"
STATUSES = ["proposed", "in-research", "accepted", "rejected", "deferred"]
REQUIRED = ["status", "layer", "area", "sub_area", "priority", "risk", "built_prototype", "built_production", "decided", "statement"]

VOCABULARY = {
    "layer": ["frontend", "backend", "data", "infra", "architecture", "content", "system"],
    "area": list(TAXONOMY),
    "sub_area": list(AREA_OF),
    "priority": ["must", "should", "could"],
    "risk": ["high", "medium", "low"],
    "built_prototype": BUILT,
    "built_production": BUILT,
}
ADR_STATUSES = ["proposed", "accepted", "deprecated"]
STATEMENT_LIMIT = 600
REPLACED = "a replaced record is deleted: name it in its successor's supersedes, then delete it"


def ids(cell: str) -> list[str]:
    """Split a semicolon-separated list, dropping the empties."""
    return [value.strip() for value in cell.split(";") if value.strip()]


def adr_id(path: Path) -> str:
    """An ADR file's id, such as ADR-0012."""
    return f"ADR-{path.name[:4]}"


def check_tags(where: str, area: str, sub_area: str, project: list[str], project_taxonomy: dict) -> list[str]:
    """Errors in one record's area, sub-area and project taxonomy entries."""
    errors = []
    if area and sub_area in AREA_OF and AREA_OF[sub_area] != area:
        errors.append(f"{where}: sub_area {sub_area!r} belongs to {AREA_OF[sub_area]!r}, not {area!r}")
    for entry in project:
        if entry not in project_taxonomy:
            errors.append(f"{where}: project_taxonomy {entry!r} is not in project_taxonomy.json")
    return errors


def check_supersedes(where: str, status: str, replaced: list[str], present: set[str]) -> list[str]:
    """Errors in the records one record says it replaces: only an accepted record replaces another, and the old one must be gone."""
    errors = []
    if replaced and status != "accepted":
        errors.append(f"{where}: supersedes is filled but status is {status!r}; only an accepted record replaces another")
    for reference in replaced:
        if not re.fullmatch(f"{ID}|{ADR_ID}", reference):
            errors.append(f"{where}: supersedes names {reference!r}, not a DDR (D12) or an ADR (ADR-0012)")
        if reference in present:
            errors.append(f"{where}: supersedes names {reference}, which is still there; {REPLACED}")
    return errors


def check_register(rows: list[dict[str, str]], project_taxonomy: dict, adr_ids: set[str]) -> tuple[list[str], list[str]]:
    """Return the register's errors and warnings."""
    errors, warnings = [], []
    known = {row["id"] for row in rows}
    if len(known) != len(rows):
        errors.append(f"{len(rows) - len(known)} duplicate id(s)")

    for row in rows:
        this = row["id"]
        new = row["decided"] >= NEW_ROWS_FROM

        if not re.fullmatch(ID, this):
            errors.append(f"{this!r}: not a valid id")
        if row["status"] == "superseded" or row["superseded_by"]:
            errors.append(f"{this}: superseded; {REPLACED}")
        elif row["status"] not in STATUSES:
            errors.append(f"{this}: status is {row['status']!r}, not an allowed value")
        for column in REQUIRED:
            if not row[column]:
                errors.append(f"{this}: {column} is empty")
        for column, allowed in VOCABULARY.items():
            if row[column] and row[column] not in allowed:
                errors.append(f"{this}: {column} is {row[column]!r}, not an allowed value")
        errors += check_tags(this, row["area"], row["sub_area"], ids(row["project_taxonomy"]), project_taxonomy)
        if row["decided"] and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["decided"]):
            errors.append(f"{this}: decided is {row['decided']!r}, not an ISO date")

        if new and not row["alternatives"]:
            errors.append(f"{this}: alternatives is empty; a decision names the approaches it chose between")
        if row["status"] in UNDECIDED and not row["settled_by"]:
            errors.append(f"{this}: {row['status']} with nothing named to settle it")

        errors += check_supersedes(this, row["status"], ids(row["supersedes"]), known | adr_ids)
        for reference in ids(row["settled_by"]):
            # A tracker issue is not a row in this file
            if not re.fullmatch(r"[A-Z]+-\d+|#?\d+", reference) and reference not in known:
                errors.append(f"{this}: settled_by names {reference}, which is not in the register")
        for adr in ids(row["adrs"]):
            if adr not in adr_ids:
                errors.append(f"{this}: adrs names {adr}, which is not an ADR in the folder")
        if len(row["statement"]) > STATEMENT_LIMIT:
            warnings.append(f"{this}: statement is {len(row['statement'])} characters; probably several rows sharing one id")
    return errors, warnings


def front_matter(name: str, text: str) -> dict[str, str]:
    """The key: value lines between an ADR's opening --- lines."""
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    if end == -1:
        raise ValueError(f"{name}: the front matter has no closing --- line")
    pairs = (line.split(":", 1) for line in text[4:end].splitlines() if ":" in line)
    return {key.strip(): value.strip() for key, value in pairs}


def check_adrs(paths: list[Path], project_taxonomy: dict, row_ids: set[str]) -> list[str]:
    """Errors in the ADRs' numbers and front matter."""
    errors = []
    adr_ids = {adr_id(path) for path in paths}
    for first, second in zip(paths, paths[1:]):
        if adr_id(first) == adr_id(second):
            errors.append(f"{first.name} and {second.name} share a number; renumber the newer one")
    for path in paths:
        meta = front_matter(path.name, path.read_text(encoding="utf-8"))
        where = path.name
        if not meta:
            errors.append(f"{where}: no front matter")
            continue
        status = meta.get("status", "")
        if status.startswith("superseded"):
            errors.append(f"{where}: {status}; {REPLACED}")
        elif status not in ADR_STATUSES:
            errors.append(f"{where}: status is {status!r}, not proposed, accepted or deprecated")
        errors += check_supersedes(where, status, ids(meta.get("supersedes", "")), row_ids | adr_ids)
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", meta.get("date", "")):
            errors.append(f"{where}: date is {meta.get('date')!r}, not an ISO date")
        for column in TAGS:
            value = meta.get(column, "")
            if not value:
                errors.append(f"{where}: {column} is missing")
            if value and value not in VOCABULARY[column]:
                errors.append(f"{where}: {column} is {value!r}, not an allowed value")
        errors += check_tags(where, meta.get("area", ""), meta.get("sub_area", ""), ids(meta.get("project_taxonomy", "")), project_taxonomy)
    return errors


def main() -> None:
    register, adr_folder = Path(sys.argv[1]), Path(sys.argv[2])
    project_taxonomy = json.loads((register.parent / "project_taxonomy.json").read_text(encoding="utf-8"))
    # utf-8-sig so the byte-order mark Excel needs does not arrive attached to the first column name
    with register.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != COLUMNS:
            sys.exit(f"register columns are {reader.fieldnames}, expected {COLUMNS}")
        rows = list(reader)

    adrs = sorted(adr_folder.glob("[0-9][0-9][0-9][0-9]-*.md"))
    errors, warnings = check_register(rows, project_taxonomy, {adr_id(path) for path in adrs})
    errors += check_adrs(adrs, project_taxonomy, {row["id"] for row in rows})
    for warning in warnings:
        print(f"warning: {warning}")
    if errors:
        print(f"\n{len(errors)} error(s) in {len(rows)} rows and {len(adrs)} ADRs:")
        for error in errors:
            print(f"  {error}")
        sys.exit(1)
    print(f"{len(rows)} rows and {len(adrs)} ADRs valid, {len(warnings)} warning(s)")


if __name__ == "__main__":
    main()
