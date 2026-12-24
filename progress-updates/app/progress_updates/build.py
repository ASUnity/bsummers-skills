"""Write the client, brief and internal pages: one self-contained HTML file each, data embedded."""

from __future__ import annotations

import base64
import json
import re
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from .folder import ProgressFolder
from .model import DataError
from .view import brief_view, build_view

_PAGE = Path(__file__).parent / "page"
_SLOT = re.compile(r"\{\{(title|data)\}\}|/\*\{\{(style|script)\}\}\*/")
# Unity's brand fonts, read from the brand pack at build time; they are licensed, so never kept in this repo.
_FONTS = {
    "UASaansSaansVF.ttf": ("UA Saans", "truetype", "100 900"),
    "UASaansMono-Medium.otf": ("UA Saans Mono", "opentype", "500"),
}
# Tried in this order: on one of the team's laptops Edge starts and never prints.
_BROWSERS = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "google-chrome",
    "chromium",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "microsoft-edge",
)
_PRINT_SECONDS = 40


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
    faces = font_faces(fonts)
    if view["page"] == "full" and view["audience"] == "client":
        # The header's One-page version opens this. The page lends it the fonts, so they are held once.
        view = view | {"one_page": _fill(brief_view(view) | {"inside": True}, "")}
    return _fill(view, faces)


def _fill(view: dict[str, Any], faces: str) -> str:
    # Every "<" in the embedded JSON becomes <, so no text in the data can open or close a tag.
    data = json.dumps(view, ensure_ascii=False).replace("<", "\\u003c")
    title = f"{view['project']['client']}: {view['project']['name']} - progress"
    # The one-pager has its own renderer. No presentation controls or detail views ship with it.
    layout = "brief" if view["page"] == "brief" else "page"
    slots = {
        "title": title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"),
        "data": data,
        "style": faces + (_PAGE / f"{layout}.css").read_text(encoding="utf-8"),
        "script": (_PAGE / f"{layout}.js").read_text(encoding="utf-8"),
    }
    # The code's notes are for whoever changes it, not for a client who views the page's source.
    for slot in ("style", "script"):
        slots[slot] = re.sub(r"/\*.*?\*/\n?", "", slots[slot], flags=re.DOTALL)
    slots["script"] = re.sub(r"^\s*//.*\n", "", slots["script"], flags=re.MULTILINE)
    template = (_PAGE / "page.html").read_text(encoding="utf-8")
    # One pass over the template, so text inserted into one slot is never read as another slot.
    return _SLOT.sub(lambda match: slots[match.group(1) or match.group(2)], template)


def write_pages(folder: ProgressFolder, out: Path, fonts: Path) -> tuple[list[Path], list[str]]:
    """Write <id>-client.html and <id>-brief.html once an update is published, and <id>-internal.html.

    The client's pages and the internal page are built apart, so an unfinished draft stops only the
    internal page. Returns the pages written and the problems that stopped any page.
    """
    folder.check(include_draft=False)
    font_faces(fonts)
    written: list[Path] = []
    problems: list[str] = []
    if folder.publications():
        written += _write_client_pages(folder, out, fonts)
    try:
        written.append(_write(build_view(folder, "internal"), out / f"{folder.project()['id']}-internal.html", fonts))
    except DataError as error:
        problems += [f"internal page not built: {problem}" for problem in error.problems]
    return written, problems


def write_preview(folder: ProgressFolder, out: Path, fonts: Path, now: datetime) -> list[Path]:
    """The client's pages as they will look once the draft is published, from a copy, so nothing is frozen."""
    with tempfile.TemporaryDirectory() as temporary:
        copy = ProgressFolder(Path(shutil.copytree(folder.root, Path(temporary) / "progress")))
        copy.publish(now)
        return _write_client_pages(copy, out, fonts, preview=True)


def _write_client_pages(folder: ProgressFolder, out: Path, fonts: Path, preview: bool = False) -> list[Path]:
    view, project_id = build_view(folder, "client") | {"preview": preview}, folder.project()["id"]
    suffix = "-preview" if preview else ""
    return [_write(view, out / f"{project_id}-client{suffix}.html", fonts),
            _write(brief_view(view), out / f"{project_id}-brief{suffix}.html", fonts)]


def _write(view: dict[str, Any], path: Path, fonts: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(view, fonts), encoding="utf-8")
    return path


def write_pdf(page: Path) -> Path:
    """The page as a PDF beside it, printed by the machine's own Chrome or Edge."""
    pdf = page.with_suffix(".pdf")
    try:
        pdf.unlink(missing_ok=True)
    except PermissionError as error:
        raise DataError([f"{pdf.name} was not written: it is open in another program. Close it and build again"]) from error
    browsers = [found for name in _BROWSERS if (found := shutil.which(name))]
    for browser in browsers:
        # A profile of its own, or a browser already open would take the request and print nothing.
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            command = [browser, "--headless", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}",
                       "--no-pdf-header-footer", f"--print-to-pdf={pdf.resolve()}", page.resolve().as_uri()]
            try:
                subprocess.run(command, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=_PRINT_SECONDS)
            except subprocess.TimeoutExpired:
                continue  # this browser hangs here; the next may not
        if pdf.is_file():
            return pdf
    raise DataError([f"{pdf.name} was not written: " + (
        f"tried {', '.join(Path(b).stem for b in browsers)}" if browsers else "Google Chrome or Microsoft Edge is needed, and neither was found")
        + ". Open the page and use Export as PDF instead"])
