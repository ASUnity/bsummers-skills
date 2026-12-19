"""Write the internal and client pages: one self-contained HTML file each, data embedded."""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any

from .folder import ProgressFolder
from .model import DataError
from .view import Audience, build_view

_PAGE = Path(__file__).parent / "page"
_SLOT = re.compile(r"\{\{(title|data)\}\}|/\*\{\{(style|script)\}\}\*/")
# Unity's brand fonts, read from the brand pack at build time; they are licensed, so never kept in this repo.
_FONTS = {
    "UASaansSaansVF.ttf": ("UA Saans", "truetype", "100 900"),
    "UASaansMono-Medium.otf": ("UA Saans Mono", "opentype", "500"),
}


def font_faces(fonts: Path) -> str:
    """The brand fonts as @font-face rules with the files inside, so the page needs nothing else to show them."""
    # shortcut: embeds the whole font files (about 600 KB a page); subset them to Latin if page size starts to matter.
    missing = [name for name in _FONTS if not (fonts / name).is_file()]
    if missing:
        raise DataError([f"{fonts}: has no {', '.join(missing)}: pass --fonts the Unity brand pack's fonts folder"])
    faces = []
    for name, (family, kind, weight) in _FONTS.items():
        data = base64.b64encode((fonts / name).read_bytes()).decode("ascii")
        faces.append(f'@font-face {{ font-family: "{family}"; src: url(data:font/{"ttf" if kind == "truetype" else "otf"};base64,{data}) '
                     f'format("{kind}"); font-weight: {weight}; font-display: swap; }}')
    return "\n".join(faces) + "\n"


def render(view: dict[str, Any], fonts: Path) -> str:
    # Every "<" in the embedded JSON becomes <, so no text in the data can open or close a tag.
    data = json.dumps(view, ensure_ascii=False).replace("<", "\\u003c")
    title = f"{view['project']['client']}: {view['project']['name']} - progress"
    slots = {
        "title": title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"),
        "data": data,
        "style": font_faces(fonts) + (_PAGE / "page.css").read_text(encoding="utf-8"),
        "script": (_PAGE / "page.js").read_text(encoding="utf-8"),
    }
    template = (_PAGE / "page.html").read_text(encoding="utf-8")
    # One pass over the template, so text inserted into one slot is never read as another slot.
    return _SLOT.sub(lambda match: slots[match.group(1) or match.group(2)], template)


def write_pages(folder: ProgressFolder, out: Path, fonts: Path) -> tuple[list[Path], list[str]]:
    """Write <id>-client.html once an update is published, and <id>-internal.html.

    Each page is built on its own, so an unfinished draft stops only the internal page. Returns the
    pages written and the problems that stopped any page.
    """
    folder.check(include_draft=False)
    font_faces(fonts)
    project_id = folder.project()["id"]
    out.mkdir(parents=True, exist_ok=True)
    audiences: list[Audience] = ["client", "internal"] if folder.publications() else ["internal"]
    written: list[Path] = []
    problems: list[str] = []
    for audience in audiences:
        try:
            page = render(build_view(folder, audience), fonts)
        except DataError as error:
            problems += [f"{audience} page not built: {problem}" for problem in error.problems]
            continue
        path = out / f"{project_id}-{audience}.html"
        path.write_text(page, encoding="utf-8")
        written.append(path)
    return written, problems
