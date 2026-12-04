"""An iPhone copy of the library that works while the computer is off.

The live iPhone page (phone.py) needs this computer to be on. This module
also writes the same pages, read-only, into one self-contained file in
iCloud Drive ("PaperFlow on iPhone/PaperFlow.html"). iCloud copies it to
the iPhone, where it opens from the Files app with the Mac off, even with
no internet once downloaded.

The file has no scripts and no links to this computer: images and
formulas are embedded, and papers and tabs open and close with <details>,
which the iPhone's file preview shows without JavaScript.
"""
from __future__ import annotations

import base64
import html
import io
import mimetypes
import os
import re
import threading
import time
from pathlib import Path

from . import APP_NAME
from . import model as M
from .library import category, load_settings, save_settings

E = html.escape
FOLDER_NAME = f"{APP_NAME} on iPhone"
FILE_NAME = f"{APP_NAME}.html"
MARK = "<!-- paperflow-offline-copy -->"
MAX_IMAGE = 8 * 1024 * 1024          # bigger figure files: placeholder
TAB_OPEN = ("overview",)              # tabs shown open when a paper opens


def icloud_root() -> Path | None:
    """The iCloud Drive folder on a Mac, or None if iCloud Drive is off."""
    d = Path.home() / "Library" / "Mobile Documents" / "com~apple~CloudDocs"
    return d if d.is_dir() else None


def target_dir() -> Path | None:
    s = load_settings()
    if s.get("offline_dir"):
        return Path(s["offline_dir"])
    root = icloud_root()
    return root / FOLDER_NAME if root else None


def enabled() -> bool:
    return bool(load_settings().get("offline_copy", True)) and \
        target_dir() is not None


def set_enabled(on: bool) -> None:
    s = load_settings()
    s["offline_copy"] = bool(on)
    save_settings(s)


# --------------------------------------------------------------------------
# building the file
# --------------------------------------------------------------------------
def _image_data(path: str) -> str | None:
    """A figure file as a data: URL, shrunk for the phone if Pillow is
    available. None if it can't be shown in a browser."""
    try:
        if os.path.getsize(path) > MAX_IMAGE * 4:
            return None
        raw = Path(path).read_bytes()
    except OSError:
        return None
    ctype = mimetypes.guess_type(path)[0] or ""
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw))
        if ctype not in ("image/png", "image/jpeg", "image/gif") or \
                im.width > 1400 or len(raw) > 600_000:
            im.thumbnail((1400, 1400))
            buf = io.BytesIO()
            if im.mode in ("RGBA", "LA", "P"):
                im.save(buf, "PNG", optimize=True)
                ctype = "image/png"
            else:
                im.convert("RGB").save(buf, "JPEG", quality=85)
                ctype = "image/jpeg"
            raw = buf.getvalue()
    except Exception:  # noqa: BLE001  (no Pillow, or not an image)
        pass
    if ctype not in ("image/png", "image/jpeg", "image/gif", "image/svg+xml",
                     "image/webp") or len(raw) > MAX_IMAGE:
        return None
    return f"data:{ctype};base64,{base64.b64encode(raw).decode()}"


_SRC = re.compile(r"src='file/figure/([^/']+)/(\d+)'")
_A_OPEN = re.compile(r"<a\b([^>]*?)\s*href=(['\"])[^'\"]*\2([^>]*)>")


def _static(body: str, views, cache: dict) -> str:
    """Make a rendered page stand alone: embed figure images and turn
    links (which point at the live server) into plain text."""
    def img(m):
        key = f"figure/{m.group(1)}/{m.group(2)}"
        if key not in cache:
            from urllib.parse import unquote
            path = views.file(unquote(key))
            cache[key] = _image_data(path) if path else None
        data = cache[key]
        return f"src='{data}'" if data else "src='' alt='Figure not available'"
    body = _SRC.sub(img, body)
    body = _A_OPEN.sub(lambda m: f"<span{m.group(1)}{m.group(3)}>", body)
    body = body.replace("</a>", "</span>")
    body = body.replace("<span class='chev'>›</span>", "")
    return body


EXTRA_CSS = """
details.paper-x{margin:0 16px 10px}
details.paper-x>summary{list-style:none;cursor:pointer;background:var(--card);
border-radius:12px;padding:12px 16px;display:flex;align-items:center;gap:12px}
details.paper-x>summary::-webkit-details-marker{display:none}
details.paper-x>summary>svg{flex:none}
details.paper-x[open]>summary{border-radius:12px 12px 0 0}
details.paper-x>.inner{background:var(--bg);padding:6px 0 10px;border:1px solid var(--card);
border-top:none;border-radius:0 0 12px 12px}
details.paper-x .card,details.paper-x .group,details.paper-x .paper,
details.paper-x .notice,details.paper-x h2{margin-left:8px;margin-right:8px}
details.tab{margin:8px 8px 0}
details.tab>summary{cursor:pointer;font-size:15px;font-weight:600;color:var(--blue);
padding:8px 10px;background:var(--fill);border-radius:9px}
details.tab>summary::-webkit-details-marker{color:var(--muted)}
details.tab[open]>summary{margin-bottom:6px}
details.tab .card,details.tab .group,details.tab .paper,details.tab h2{margin-left:0;margin-right:0}
.offline{background:color-mix(in srgb,var(--blue) 12%,var(--card));border-radius:12px;
margin:0 16px 14px;padding:12px 14px;font-size:14px}
"""


def build_html() -> str:
    from .phone import CSS
    from .phone_views import TABS, PaperFlowPhone, _pill, _ring
    from .library import overall_progress, scan
    views = PaperFlowPhone(ui=None)
    views.editing = False
    cache: dict = {}
    papers = [e for e in scan() if "data" in e]
    groups = [("In progress", "active"), ("Submitted", "submitted"),
              ("Accepted", "accepted"), ("Archived", "archived")]
    out = []
    for label, cat in groups:
        items = sorted([e for e in papers if category(e["data"]) == cat],
                       key=lambda e: -e["mtime"])
        if not items:
            continue
        out.append(f"<h2>{label}</h2>")
        for e in items:
            p = e["data"]
            key = Path(e["path"]).name[: -len(M.FILE_SUFFIX)]
            tabs = []
            for t, lab in TABS:
                try:
                    _title, body = views.render("paper", {"id": key, "tab": t})
                    body = body.split("</div>", 1)[1] if body.startswith(
                        "<div class='seg'>") else body
                except Exception as exc:  # noqa: BLE001  (one bad tab)
                    body = (f"<div class='card muted'>Could not show this "
                            f"part ({E(str(exc))}).</div>")
                tabs.append(f"<details class='tab'{' open' if t in TAB_OPEN else ''}>"
                            f"<summary>{lab}</summary>"
                            f"{_static(body, views, cache)}</details>")
            out.append(
                f"<details class='paper-x'><summary>{_ring(overall_progress(p))}"
                f"<div class='grow'><div style='font-weight:600'>"
                f"{E(M.display_title(p))}</div><div class='sub small muted'>"
                f"{E(p['meta'].get('journal') or 'No journal yet')}</div>"
                f"<div class='sub small'>{_pill(p)}</div></div></summary>"
                f"<div class='inner'>{''.join(tabs)}</div></details>")
    if not papers:
        out.append("<div class='card muted'>No papers yet.</div>")
    when = time.strftime("%d %b %Y, %H:%M")
    note = (f"<div class='offline'>Copy saved by {E(APP_NAME)} on {when}. "
            "Read-only: it works with the computer off. To make changes, "
            f"use {E(APP_NAME)} on the computer or its live iPhone page."
            "</div>")
    return f"""<!doctype html>{MARK}<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{E(APP_NAME)}</title><style>{CSS}{EXTRA_CSS}</style></head>
<body><div class="top"></div><h1>{E(APP_NAME)}</h1>{note}{''.join(out)}
<div class="foot">Tap a paper to open it, then tap a part (Status, Paper...).
Saved {when}.</div></body></html>"""


def write(dest: Path | None = None) -> Path | None:
    """Write the copy (only if its content changed). Returns the file."""
    dest = dest or target_dir()
    if dest is None:
        return None
    dest.mkdir(parents=True, exist_ok=True)
    doc = build_html()
    f = dest / FILE_NAME
    # The time stamp changes every run; compare without it.
    strip = re.compile(r"\d{2} \w{3} \d{4}, \d{2}:\d{2}")
    try:
        old = f.read_text(encoding="utf-8")
        if strip.sub("", old) == strip.sub("", doc):
            return f
    except OSError:
        pass
    tmp = dest / (FILE_NAME + ".part")
    tmp.write_text(doc, encoding="utf-8")
    os.replace(tmp, f)
    return f


class Keeper:
    """Rewrites the copy in the background whenever the library changes."""

    def __init__(self, tk_root, every_ms: int = 15000):
        self.root = tk_root
        self.every = every_ms
        self.last = None
        self.busy = False
        self.error = ""
        self.root.after(4000, self._tick)

    def _stamp(self):
        from .phone_views import PaperFlowPhone
        return PaperFlowPhone().stamp()

    def _tick(self):
        try:
            if enabled() and not self.busy:
                s = self._stamp()
                if s != self.last:
                    self.run(s)
        except Exception:  # noqa: BLE001  (never disturb the app)
            pass
        try:
            self.root.after(self.every, self._tick)
        except Exception:  # noqa: BLE001  (window closed)
            pass

    def run(self, stamp=None, wait=False):
        self.busy = True

        def work():
            try:
                write()
                self.last = stamp
                self.error = ""
            except Exception as exc:  # noqa: BLE001
                self.error = str(exc)
            finally:
                self.busy = False
        t = threading.Thread(target=work, daemon=True)
        t.start()
        if wait:
            t.join(30)
