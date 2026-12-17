"""Write the internal and client pages: one self-contained HTML file each, data embedded."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .folder import ProgressFolder
from .model import DataError
from .view import Audience, build_view

_PAGE = Path(__file__).parent / "page"
_SLOT = re.compile(r"\{\{(title|data)\}\}|/\*\{\{(style|script)\}\}\*/")


def render(view: dict[str, Any]) -> str:
    # Every "<" in the embedded JSON becomes <, so no text in the data can open or close a tag.
    data = json.dumps(view, ensure_ascii=False).replace("<", "\\u003c")
    title = f"{view['project']['client']}: {view['project']['name']} - progress"
    slots = {
        "title": title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"),
        "data": data,
        "style": (_PAGE / "page.css").read_text(encoding="utf-8"),
        "script": (_PAGE / "page.js").read_text(encoding="utf-8"),
    }
    template = (_PAGE / "page.html").read_text(encoding="utf-8")
    # One pass over the template, so text inserted into one slot is never read as another slot.
    return _SLOT.sub(lambda match: slots[match.group(1) or match.group(2)], template)


def write_pages(folder: ProgressFolder, out: Path) -> tuple[list[Path], list[str]]:
    """Write <id>-client.html once an update is published, and <id>-internal.html.

    Each page is built on its own, so an unfinished draft stops only the internal page. Returns the
    pages written and the problems that stopped any page.
    """
    folder.check(include_draft=False)
    project_id = folder.project()["id"]
    out.mkdir(parents=True, exist_ok=True)
    audiences: list[Audience] = ["client", "internal"] if folder.publications() else ["internal"]
    written: list[Path] = []
    problems: list[str] = []
    for audience in audiences:
        try:
            page = render(build_view(folder, audience))
        except DataError as error:
            problems += [f"{audience} page not built: {problem}" for problem in error.problems]
            continue
        path = out / f"{project_id}-{audience}.html"
        path.write_text(page, encoding="utf-8")
        written.append(path)
    return written, problems
