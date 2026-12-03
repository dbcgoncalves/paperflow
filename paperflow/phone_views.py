"""PaperFlow's pages for the iPhone view (see phone.py).

Pages are read from the paper files in the library folder (saved
automatically by the app), never from the open windows, so the phone
always sees a consistent, saved state.

Changes from the phone (``post``) go through the app: the change runs on
the app's own thread, on the open window's paper if the paper is open
(so the window shows it at once and its autosave cannot undo it), or on
the file otherwise. Every edit form carries a fingerprint of the text it
started from; if that text was changed on the computer in the meantime,
nothing is overwritten and the phone shows both versions.
"""
from __future__ import annotations

import base64
import hashlib
import html
import io
import math
import os
import re
import threading
import urllib.parse
from pathlib import Path

from . import checks as C
from . import drafting as D
from . import guide as G
from . import latex as L
from . import model as M
from . import preview as PV
from .library import (ACTIVE, SUBMITTED, ago, category, library_dir,
                      overall_progress, scan, status_colors)

E = html.escape
SLIDE_STATUS = ["to do", "draft", "done"]
_LOCK = threading.Lock()      # file changes when the app window is absent

# Fields the phone may change: path -> (label, kind, options).
# kind: line, date, text, long, choice. List items are addressed by id:
# "slides/<id>/title", "figures/<id>/message", "sections/<key>/text".
FIELDS = {
    "meta.working_title": ("Working title", "line"),
    "meta.authors": ("Authors (comma-separated)", "line"),
    "meta.affiliations": ("Affiliations", "line"),
    "meta.corresponding": ("Corresponding author", "line"),
    "meta.journal": ("Target journal", "line"),
    "meta.article_type": ("Article type", "line"),
    "meta.deadline": ("Target submission date", "date"),
    "meta.status": ("Status", "choice", M.STATUS_OPTIONS),
    "meta.word_limit": ("Word limit (body)", "line"),
    "meta.abstract_word_limit": ("Abstract word limit", "line"),
    "meta.notes": ("Notes", "text"),
    "three_point.superiority": ("Superiority over the most relevant "
                                "literature", "text"),
    "three_point.single_word": ("The catch in a single word (noun)", "line"),
    "three_point.value": ("A. Value", "text"),
    "three_point.value_kind": ("Kind of Value", "choice", G.VALUE_KINDS),
    "three_point.trick": ("B. Trick", "text"),
    "three_point.trick_kind": ("Kind of Trick", "choice", G.TRICK_KINDS),
    "three_point.problem": ("C. Solved Problem", "text"),
    "three_point.problem_negated": ("D. Value + no / not", "text"),
    "three_point.problem_positive": ("E. D without no / not (same meaning)",
                                     "text"),
    "logic.cause": ("Cause", "text"),
    "logic.effect": ("Effect", "text"),
    "logic.reality": ("Problem (reality)", "text"),
    "logic.trick": ("Trick", "text"),
    "logic.antieffect": ("Antieffect", "text"),
    "logic.value": ("Value", "text"),
    "logic.expectation": ("Expectation", "text"),
    "logic.problem": ("Problem", "text"),
    "title.F": ("Title F (Value + conjunction + Trick)", "text"),
    "title.G": ("Title G (variant)", "text"),
    "title.chosen": ("Title to use", "choice", [("F", "Title F"),
                                                ("G", "Title G")]),
    "abstract.topic": ("1. Topic sentence", "text"),
    "abstract.trick_effect": ("2. Trick and its effect", "text"),
    "abstract.trick_details": ("3. Details of the Trick", "text"),
    "abstract.evaluation": ("4. Evaluation", "text"),
    "intro.applications": ("Introduction: applications", "text"),
    "intro.most_relevant": ("Introduction: most relevant work", "text"),
    "intro.last_paragraph": ("Introduction: last paragraph", "text"),
}
ITEM_FIELDS = {
    "slides": ("id", {
        "title": ("Slide title", "line"),
        "message": ("Key message (one sentence)", "text"),
        "content": ("Content (bullets, one per line)", "text"),
        "figures": ("Figures / tables on this slide", "line"),
        "status": ("Status", "choice", SLIDE_STATUS),
        "role": ("Role", "choice", [(k, v[0]) for k, v in
                                    M.SLIDE_ROLES.items()]),
    }),
    "sections": ("key", {
        "text": ("Text", "long"),
        "heading": ("Heading", "line"),
    }),
    "figures": ("id", {
        "title": ("Figure title", "line"),
        "message": ("Message of the figure (one sentence)", "text"),
        "extra": ("Comments, exceptions, partial observations", "text"),
        "description": ("In-text description", "text"),
    }),
}


def field_spec(path: str):
    """(label, kind, options) for an editable path, or None."""
    if path in FIELDS:
        spec = FIELDS[path]
    else:
        parts = path.split("/")
        if len(parts) != 3 or parts[0] not in ITEM_FIELDS:
            return None
        spec = ITEM_FIELDS[parts[0]][1].get(parts[2])
        if spec is None:
            return None
    return spec[0], spec[1], (spec[2] if len(spec) > 2 else None)


def _item(p: dict, kind: str, ident: str):
    idkey = ITEM_FIELDS[kind][0]
    for it in p.get(kind, []):
        if str(it.get(idkey)) == ident:
            return it
    return None


def get_field(p: dict, path: str):
    """Current value of an editable field, or None if it does not exist."""
    if field_spec(path) is None:
        return None
    if path in FIELDS:
        v = M.get_path(p, path, None)
        return None if v is None else str(v)
    kind, ident, key = path.split("/")
    it = _item(p, kind, ident)
    return None if it is None else str(it.get(key, ""))


def set_field(p: dict, path: str, value: str) -> None:
    if path in FIELDS:
        M.set_path(p, path, value)
        return
    kind, ident, key = path.split("/")
    it = _item(p, kind, ident)
    it[key] = value
    if kind == "slides" and key == "role":    # as the Slides page does
        it["section"] = M.SLIDE_ROLES.get(value, M.SLIDE_ROLES["other"])[2]


def fingerprint(value) -> str:
    v = str(value or "").replace("\r\n", "\n")
    return hashlib.sha256(v.encode("utf-8")).hexdigest()[:20]


def _opts(options):
    return [(o, o) if isinstance(o, str) else o for o in options or []]


# short guidance shown under the edit box (from the desktop stage)
HINTS = {
    "three_point.value": "First / best in the world: how does it make users "
                         "happy? A noun phrase of at most about 80 characters.",
    "three_point.trick": "The solution that realises the Value, your "
                         "novelty. A noun phrase of at most about 80 "
                         "characters.",
    "three_point.problem": "Negative; found in the most relevant "
                           "conventional work. A noun phrase of at most about "
                           "80 characters.",
    "three_point.superiority": "Step 1: what is superior compared with the "
                               "most relevant literature.",
    "three_point.single_word": "Step 2: ONE word (a noun) that is the catch. "
                               "Step 3: sharpen it and re-confirm it is first "
                               "in the world.",
    "three_point.problem_negated": "Write the Value with 'no' or 'not'.",
    "three_point.problem_positive": "Say the same as D without 'no/not' (it "
                                    "may not exist). Use D or E to sharpen C.",
}
LIMITS = {"three_point.value": 80, "three_point.trick": 80,
          "three_point.problem": 80}

TABS = [("overview", "Status"), ("three_point", "3-Point"), ("logic", "Logic"), ("slides", "Slides"),
        ("manuscript", "Paper"), ("figures", "Figures"), ("review", "Review")]


_MATH: dict = {}


def math_img(expr: str, display: bool = False) -> str:
    """Formula drawn on this computer (no internet needed on the phone).
    Returns an <img> tag, or "" if Matplotlib is not available."""
    key = (expr, display)
    if key in _MATH:
        return _MATH[key]
    tag = ""
    try:
        import matplotlib
        from matplotlib import font_manager
        from matplotlib.font_manager import FontProperties
        from matplotlib.mathtext import math_to_image
        try:
            font_manager.findfont("Arial", fallback_to_default=False)
            matplotlib.rcParams.update({
                "mathtext.fontset": "custom", "mathtext.rm": "Arial",
                "mathtext.it": "Arial:italic", "mathtext.bf": "Arial:bold"})
        except ValueError:
            matplotlib.rcParams["mathtext.fontset"] = "dejavusans"
        size = 13.5 if display else 12.5        # pt, matches the 15 px text
        buf = io.BytesIO()
        math_to_image(f"${PV._math_src(expr)}$", buf, dpi=144 * 1.39,
                      format="png", prop=FontProperties(size=size),
                      color="#111111")
        data = buf.getvalue()
        w = int.from_bytes(data[16:20], "big")
        h = int.from_bytes(data[20:24], "big")
        scale = 1 / 2.78                        # 2x for Retina, in CSS px
        style = (f"width:{w*scale:.1f}px;height:{h*scale:.1f}px;"
                 + ("" if display else "vertical-align:middle;"))
        tag = (f"<img alt='{E(expr)}' style='{style}' src='data:image/png;"
               f"base64,{base64.b64encode(data).decode()}'>")
    except Exception:  # noqa: BLE001  (no Matplotlib, or unsupported maths)
        tag = ""
    _MATH[key] = tag
    return tag


def _q(s: str) -> str:
    return urllib.parse.quote(s, safe="")


def _ring(v: float, size=44, color="var(--blue)") -> str:
    r = size / 2 - 4
    c = 2 * math.pi * r
    done = v >= 0.999
    col = "var(--green)" if done else color
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}">'
            f'<circle cx="{size/2}" cy="{size/2}" r="{r}" fill="none" '
            f'stroke="var(--fill)" stroke-width="5"/>'
            f'<circle cx="{size/2}" cy="{size/2}" r="{r}" fill="none" '
            f'stroke="{col}" stroke-width="5" stroke-linecap="round" '
            f'stroke-dasharray="{c * v:.1f} {c:.1f}" '
            f'transform="rotate(-90 {size/2} {size/2})"/>'
            f'<text x="50%" y="54%" text-anchor="middle" font-size="{size/4:.0f}" '
            f'font-weight="600" fill="var(--text)">{int(round(v * 100))}</text>'
            f'</svg>')


def _pill(p) -> str:
    fg, bg = status_colors(p)
    label = "Archived" if p["meta"].get("archived") else p["meta"]["status"]
    return f'<span class="pill" style="color:{fg};background:{bg}">{E(label)}</span>'


def _hidden(**kw) -> str:
    return "".join(f"<input type='hidden' name='{k}' value='{E(str(v))}'>"
                   for k, v in kw.items())


class PaperFlowPhone:
    """Provider for phone.PhoneServer.

    ui: the Library window, which runs phone changes on the app's thread
    (``run_from_thread`` and ``phone_edit``). Without it (tests, or a
    server used on its own) changes go straight to the files."""

    def __init__(self, ui=None):
        self.ui = ui
        self.editing = False

    def pages(self):
        return [("", "Papers")]

    def stamp(self) -> str:
        d = library_dir()
        files = list(d.glob("*" + M.FILE_SUFFIX))
        return f"{len(files)}:{max((f.stat().st_mtime for f in files), default=0):.0f}"

    def _papers(self):
        return [e for e in scan() if "data" in e]

    def _find(self, key):
        for e in self._papers():
            if Path(e["path"]).name[: -len(M.FILE_SUFFIX)] == key:
                return e
        return None

    # ------------------------------------------------------------ changes
    def _apply(self, path: str, fn):
        """Run fn(paper) -> dict on the paper at *path* and save it if the
        result says {"changed": True}."""
        if self.ui is not None:
            return self.ui.run_from_thread(lambda: self.ui.phone_edit(path, fn))
        with _LOCK:
            p = M.load_project(path)
            res = fn(p)
            if res.get("changed"):
                M.save_project(path, p)
            return res

    def _create(self, title: str) -> str:
        from .library import new_paper_path

        def make():
            p = M.default_project()
            p["meta"]["working_title"] = title
            path = new_paper_path(title)
            M.save_project(str(path), p)
            if self.ui is not None:
                self.ui.refresh_soon()
            return path.name[: -len(M.FILE_SUFFIX)]
        if self.ui is not None:
            return self.ui.run_from_thread(make)
        with _LOCK:
            return make()

    def post(self, path, form):
        if path == "new":
            title = " ".join(form.get("title", "").split())
            key = self._create(title)
            return "redirect", f"paper?id={_q(key)}"
        e = self._find(form.get("id", ""))
        if not e:
            return ("Not found", "<div class='card'>This paper is no longer "
                    "in the library.</div>", 404)
        key = Path(e["path"]).name[: -len(M.FILE_SUFFIX)]
        back = form.get("back") or f"paper?id={_q(key)}"
        if not re.match(r"^[A-Za-z0-9_?=&%.\-/]*$", back) or "//" in back:
            back = f"paper?id={_q(key)}"
        if path == "save":
            return self._post_save(e, key, form, back)
        if path == "toggle":
            return self._post_toggle(e, form, back)
        if path == "slide":
            return self._post_slide(e, key, form, back)
        if path == "tp":
            return self._post_tp(e, form, back)
        return "Not found", "", 404

    def _post_tp(self, e, form, back):
        """3-Point helpers, as the buttons on the computer do."""
        op = form.get("op")

        def change(p):
            tp = p["three_point"]
            if op == "fill_d":
                if not tp["value"].strip():
                    return {}
                new = D.compose_solved_problem(tp["value"])
                if tp["problem_negated"] == new:
                    return {"changed": False}
                tp["problem_negated"] = new
            elif op == "e_to_c":
                new = (tp["problem_positive"].strip()
                       or tp["problem_negated"].strip())
                if not new or tp["problem"] == new:
                    return {"changed": False}
                tp["problem"] = new
            elif op == "snapshot":
                import datetime as _dt
                tp["history"].append({
                    "time": _dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "value": tp["value"], "trick": tp["trick"],
                    "problem": tp["problem"],
                    "note": " ".join(form.get("note", "").split())})
            elif op == "restore":
                i = form.get("i", "")
                h = tp["history"]
                if not i.isdigit() or int(i) >= len(h) or \
                        h[int(i)].get("time") != form.get("t"):
                    return {}
                for k in ("value", "trick", "problem"):
                    tp[k] = h[int(i)][k]
            else:
                return {}
            return {"changed": True}
        self._apply(e["path"], change)
        return "redirect", back

    def _post_save(self, e, key, form, back):
        f = form.get("f", "")
        spec = field_spec(f)
        if spec is None:
            return "Not found", "<div class='card'>This field cannot be "\
                "changed from the phone.</div>", 404
        label, kind, options = spec
        value = form.get("value", "")
        if kind in ("line", "date", "choice"):
            value = " ".join(value.split())
        if kind == "date" and value:
            try:
                import datetime as _dt
                _dt.date.fromisoformat(value)
            except ValueError:
                return self._edit_page(e, key, f, back, value,
                                       note="Use a date like 2027-03-31.")
        if kind == "choice" and value not in [k for k, _ in _opts(options)]:
            return "Not allowed", "", 400
        orig, force = form.get("h", ""), form.get("force") == "1"

        def change(p):
            cur = get_field(p, f)
            if cur is None:
                return {"gone": True}
            if not force and fingerprint(cur) != orig:
                return {"conflict": cur}
            if cur == value:
                return {"changed": False}
            set_field(p, f, value)
            return {"changed": True}
        res = self._apply(e["path"], change)
        if res.get("gone"):
            return ("Not found", "<div class='card'>This item was deleted on "
                    "the computer.</div>", 409)
        if "conflict" in res:
            return self._conflict_page(key, f, label, res["conflict"], value,
                                       back)
        return "redirect", back

    def _post_toggle(self, e, form, back):
        what, k, on = form.get("what"), form.get("k", ""), form.get("v") == "1"

        def change(p):
            if what == "review":
                if k not in dict(M.REVIEWER_CHECKS):
                    return {}
                checks = p["review"].setdefault("checks", {})
                if bool(checks.get(k)) == on:
                    return {"changed": False}
                checks[k] = on
            elif what == "submission":
                items = p["submission"]["checklist"]
                i = int(k) if k.isdigit() else -1
                if not 0 <= i < len(items) or \
                        items[i].get("item") != form.get("item"):
                    return {}
                if bool(items[i].get("done")) == on:
                    return {"changed": False}
                items[i]["done"] = on
            elif what == "tp":
                if k not in dict(M.THREE_POINT_CHECKS):
                    return {}
                checks = p["three_point"].setdefault("checks", {})
                if bool(checks.get(k)) == on:
                    return {"changed": False}
                checks[k] = on
            elif what == "archived":
                if bool(p["meta"].get("archived")) == on:
                    return {"changed": False}
                p["meta"]["archived"] = on
            else:
                return {}
            return {"changed": True}
        self._apply(e["path"], change)
        return "redirect", back

    def _post_slide(self, e, key, form, back):
        op, sid = form.get("op"), form.get("s", "")
        res_box = {}

        def change(p):
            slides = p["slides"]
            if op == "add":
                s = M.new_slide("other", "New slide")
                slides.append(s)
                res_box["new"] = s["id"]
                return {"changed": True}
            idx = next((i for i, s in enumerate(slides) if s["id"] == sid),
                       None)
            if idx is None:
                return {}
            if op == "delete":
                del slides[idx]
            elif op == "up" and idx > 0:
                slides[idx - 1], slides[idx] = slides[idx], slides[idx - 1]
            elif op == "down" and idx < len(slides) - 1:
                slides[idx + 1], slides[idx] = slides[idx], slides[idx + 1]
            else:
                return {"changed": False}
            return {"changed": True}
        self._apply(e["path"], change)
        if op == "add" and "new" in res_box:
            return "redirect", f"slide?id={_q(key)}&s={res_box['new']}"
        if op == "delete":
            return "redirect", f"paper?id={_q(key)}&tab=slides"
        return "redirect", back

    # ------------------------------------------------------------ edit UI
    def _erow(self, key, path, label, value, back, color=None, empty="not yet",
              plain=False):
        """A list row showing a field; a link to its edit page when the
        phone may change data."""
        lab = (f"<div class='sub' style='{'color:' + color + ';' if color else ''}"
               f"font-weight:600'>{E(label)}</div>")
        val = (E(value) if value else f"<span class='muted'>{E(empty)}</span>")
        if plain:
            val = f"<div class='small' style='white-space:pre-wrap'>{val}</div>"
        if not self.editing:
            return f"<div class='row'><div class='grow'>{lab}{val}</div></div>"
        href = (f"edit?id={_q(key)}&f={_q(path)}&back={_q(back)}")
        return (f"<a class='row' href='{href}'><div class='grow'>{lab}{val}"
                f"</div><span class='chev'>›</span></a>")

    def _toggle_row(self, key, what, k, label, on, back, extra=None):
        mark = ("<span style='color:var(--green);font-size:22px'>●</span>" if on
                else "<span style='color:var(--muted);font-size:22px'>○</span>")
        inner = f"{mark}<div class='grow'>{E(label)}</div>"
        if not self.editing:
            return f"<div class='row'>{inner}</div>"
        return (f"<form method='post' action='toggle'>"
                + _hidden(id=key, what=what, k=k, v="0" if on else "1",
                          back=back, **(extra or {}))
                + f"<button class='row' type='submit'>{inner}</button></form>")

    def _edit_page(self, e, key, f, back, value=None, note=""):
        spec = field_spec(f)
        p = e["data"]
        cur = get_field(p, f) if spec else None
        if spec is None or cur is None:
            return "Not found", "<div class='card'>Nothing to edit here.</div>"
        label, kind, options = spec
        hint = ""
        if value is None:
            value = cur
            if f == "sections/abstract/text" and not cur.strip():
                value = M.assembled_abstract(p)
                hint = ("Starts from the abstract assembled in stage 5. Saving "
                        "it here makes it the final abstract text.")
        hidden = _hidden(id=key, f=f, h=fingerprint(cur), back=back)
        out = []
        if note:
            out.append(f"<div class='notice'>{E(note)}</div>")
        where = M.display_title(p)
        sec = None
        if f.startswith(("sections/", "slides/", "figures/")):
            kind_, ident, _ = f.split("/")
            it = _item(p, kind_, ident)
            if kind_ == "sections":
                sec = it
                if f.endswith("/text"):
                    label, where = it.get("heading", "") or label, "Section text"
                else:
                    where = it.get("heading", "")
            elif kind_ == "slides":
                where = f"Slide: {it.get('title') or 'untitled'}"
            else:
                where = f"Figure: {it.get('title') or 'untitled'}"
        out.append(f"<div class='hint' style='margin:0 20px 10px'>{E(where)}</div>")
        out.append(f"<form class='edit' method='post' action='save'>{hidden}")
        if kind == "choice":
            out.append("<div class='opts'>")
            for k, lab in _opts(options):
                on = " class='on'" if k == cur else ""
                out.append(f"<button type='submit' name='value' value='{E(k)}'"
                           f"{on}>{E(lab)}</button>")
            out.append("</div><div class='btns'><a class='btn' href='"
                       f"{E(back)}'>Cancel</a></div></form>")
            return label, "".join(out)
        if kind == "line":
            box = (f"<input type='text' name='value' value='{E(value)}' "
                   "autocomplete='off'>")
        elif kind == "date":
            box = f"<input type='date' name='value' value='{E(value)}'>"
        else:
            cls = " class='long'" if kind == "long" else ""
            if f in LIMITS:
                cls += f" data-limit='{LIMITS[f]}'"
            box = f"<textarea name='value'{cls}>{E(value)}</textarea>"
        out.append(f"<div class='field'>{box}</div>")
        if sec is not None and L.is_latex(p):
            hint = (hint + " " if hint else "") + (
                "LaTeX: $...$ for maths, \\cite{key}, \\ref{fig:1}. A blank "
                "line starts a new paragraph.")
        if f in HINTS:
            hint = HINTS[f]
        if f in LIMITS:
            hint += (f" <span data-count>{len(value.strip())}</span> / "
                     f"{LIMITS[f]} characters.")
        elif kind in ("text", "long"):
            n = C.word_count(value)
            hint = (hint + " " if hint else "") + f"{n} words when opened."
        if hint:
            safe = E(hint)
            if f in LIMITS:   # keep the live counter tag
                safe = re.sub(r"&lt;span data-count&gt;(\d+)&lt;/span&gt;",
                              r"<span data-count>\1</span>", safe)
            out.append(f"<div class='hint'>{safe}</div>")
        out.append(f"<div class='btns'><a class='btn' href='{E(back)}'>Cancel"
                   "</a><button class='btn primary' type='submit'>Save</button>"
                   "</div></form>")
        return label, "".join(out)

    def _conflict_page(self, key, f, label, theirs, mine, back):
        spec = field_spec(f)
        long = spec and spec[1] == "long"
        out = ["<div class='notice'>This was changed on the computer while "
               "you were editing. Nothing was overwritten. Choose which "
               "version to keep; you can also edit yours below first.</div>",
               "<h2>On the computer now</h2>",
               f"<div class='card small mine'>{E(theirs) or '<i>empty</i>'}</div>",
               "<h2>Yours</h2><form class='edit' method='post' action='save'>",
               _hidden(id=key, f=f, h=fingerprint(theirs), back=back, force="1"),
               f"<div class='field'><textarea name='value'"
               f"{' class=long' if long else ''}>{E(mine)}</textarea></div>",
               f"<div class='btns'><a class='btn' href='{E(back)}'>Keep the "
               "computer's</a><button class='btn primary' type='submit'>Save "
               "mine</button></div></form>"]
        return f"{label}: two versions", "".join(out), 409

    def _slide_page(self, e, key, sid):
        p = e["data"]
        s = next((x for x in p["slides"] if x["id"] == sid), None)
        if s is None:
            return "Not found", "<div class='card'>This slide was deleted.</div>"
        i = p["slides"].index(s) + 1
        back = f"slide?id={_q(key)}&s={sid}"
        out = ["<div class='group'>"]
        for k in ("title", "message", "content", "figures"):
            lab = ITEM_FIELDS["slides"][1][k][0]
            out.append(self._erow(key, f"slides/{sid}/{k}", lab, s.get(k, ""),
                                  back, plain=(k == "content")))
        role = M.SLIDE_ROLES.get(s["role"], M.SLIDE_ROLES["other"])[0]
        out.append(self._erow(key, f"slides/{sid}/role", "Role", role, back))
        out.append("</div><h2>Status</h2>")
        if self.editing:
            out.append("<form method='post' action='save'>" + _hidden(
                id=key, f=f"slides/{sid}/status", h=fingerprint(s["status"]),
                back=back) + "<div class='opts'>")
            for st in SLIDE_STATUS:
                on = " class='on'" if st == s["status"] else ""
                out.append(f"<button type='submit' name='value' value='{st}'"
                           f"{on}>{st}</button>")
            out.append("</div></form>")
            out.append("<h2>Order</h2><div class='btns' style='margin-top:0'>")
            for op, lab in (("up", "Move up"), ("down", "Move down")):
                out.append("<form method='post' action='slide' style='flex:1'>"
                           + _hidden(id=key, s=sid, op=op, back=back)
                           + f"<button class='btn' type='submit' style='width:"
                           f"100%'>{lab}</button></form>")
            out.append("</div><div class='btns'><form method='post' "
                       "action='slide' style='flex:1' data-confirm='Delete "
                       "this slide?'>" + _hidden(id=key, s=sid, op="delete",
                                                 back=back)
                       + "<button class='btn danger' type='submit' style="
                       "'width:100%'>Delete slide</button></form></div>")
        else:
            out.append(f"<div class='card'>{E(s['status'])}</div>")
        return f"Slide {i}", "".join(out)

    def file(self, key):
        # figure/<paper key>/<n>
        parts = key.split("/")
        if len(parts) == 3 and parts[0] == "figure":
            e = self._find(parts[1])
            if e:
                figs = e["data"]["figures"]
                try:
                    f = figs[int(parts[2]) - 1]
                except (ValueError, IndexError):
                    return None
                return f.get("file") or None
        return None

    def head(self, path, q):
        try:
            import matplotlib  # noqa: F401  (maths drawn on the computer)
            return ""
        except ImportError:
            pass
        if path.startswith("paper") and q.get("tab") == "manuscript":
            return ("<script>window.MathJax={tex:{inlineMath:[['\\\\(','\\\\)']]},"
                    "svg:{fontCache:'global'}};</script><script async "
                    "src='https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-svg.js'>"
                    "</script>")
        return ""

    # ------------------------------------------------------------------ pages
    def render(self, path, q):
        if path == "":
            return self._home(q)
        if path == "paper":
            e = self._find(q.get("id", ""))
            if not e:
                return "Not found", '<div class="card">This paper is no longer in the library.</div>'
            tab = q.get("tab", "overview")
            return M.display_title(e["data"]), self._paper(e, tab)
        if path in ("edit", "slide"):
            e = self._find(q.get("id", ""))
            if not e:
                return "Not found", '<div class="card">This paper is no longer in the library.</div>'
            key = Path(e["path"]).name[: -len(M.FILE_SUFFIX)]
            if path == "slide":
                return self._slide_page(e, key, q.get("s", ""))
            if not self.editing:
                return "View only", ("<div class='card'>Changes from the "
                                     "iPhone are switched off in PaperFlow on "
                                     "the computer (Show on iPhone).</div>")
            back = q.get("back") or f"paper?id={_q(key)}"
            if not re.match(r"^[A-Za-z0-9_?=&%.\-/]*$", back) or "//" in back:
                back = f"paper?id={_q(key)}"
            return self._edit_page(e, key, q.get("f", ""), back)
        if path == "new" and self.editing:
            return "New Paper", (
                "<form class='edit' method='post' action='new'><div class="
                "'field'><input type='text' name='title' placeholder='Working "
                "title' autocomplete='off' autofocus></div><div class='hint'>"
                "You can change it later.</div><div class='btns'><a class='btn'"
                " href='./'>Cancel</a><button class='btn primary' type="
                "'submit'>Create</button></div></form>")
        return "Not found", ""

    def _home(self, q):
        papers = self._papers()
        show_arch = q.get("archived") == "1"
        groups = [("In progress", "active"), ("Submitted", "submitted"),
                  ("Accepted", "accepted")]
        if show_arch:
            groups = [("Archived", "archived")]
        out = []
        for label, cat in groups:
            items = sorted([e for e in papers if category(e["data"]) == cat],
                           key=lambda e: -e["mtime"])
            if not items:
                continue
            out.append(f"<h2>{label}</h2><div class='group'>")
            for e in items:
                p = e["data"]
                key = Path(e["path"]).name[: -len(M.FILE_SUFFIX)]
                d = C.days_left(p["meta"].get("deadline", ""))
                due = ""
                if d is not None and cat == "active":
                    col = "var(--red)" if d < 7 else "var(--muted)"
                    due = (f"<div class='sub' style='color:{col}'>"
                           f"{d} days left</div>" if d >= 0 else
                           f"<div class='sub' style='color:var(--red)'>{-d} days "
                           "overdue</div>")
                out.append(
                    f"<a class='row' href='paper?id={_q(key)}'>"
                    f"{_ring(overall_progress(p))}<div class='grow'>"
                    f"<div style='font-weight:600'>{E(M.display_title(p))}</div>"
                    f"<div class='sub'>{E(p['meta'].get('journal') or 'No journal yet')}"
                    f"</div><div class='sub'>{_pill(p)} Edited {ago(e['mtime'])}{due}"
                    f"</div></div><span class='chev'>›</span></a>")
            out.append("</div>")
        n_arch = sum(1 for e in papers if category(e["data"]) == "archived")
        if not show_arch and n_arch:
            out.append(f"<h2></h2><div class='group'><a class='row' "
                       f"href='?archived=1'><div class='grow'>Archived</div>"
                       f"<span class='sub'>{n_arch}</span><span class='chev'>"
                       f"›</span></a></div>")
        if self.editing and not show_arch:
            out.append("<h2></h2><div class='group'><a class='row' href='new'>"
                       "<div class='grow' style='color:var(--blue)'>New Paper"
                       "</div><span class='chev'>›</span></a></div>")
        elif not papers:
            out.append("<div class='card muted'>No papers yet. Start one in "
                       "PaperFlow on your computer.</div>")
        return ("Archived" if show_arch else "Papers"), "".join(out)

    def _paper(self, e, tab):
        p = e["data"]
        key = Path(e["path"]).name[: -len(M.FILE_SUFFIX)]
        seg = "".join(f"<a class='{'on' if t == tab else ''}' "
                      f"href='paper?id={_q(key)}&tab={t}'>{lab}</a>"
                      for t, lab in TABS)
        body = {"overview": self._overview, "logic": self._logic,
                "three_point": self._three_point,
                "slides": self._slides, "manuscript": self._manuscript,
                "figures": self._figures, "review": self._review
                }.get(tab, self._overview)(p, key, e)
        return f"<div class='seg'>{seg}</div>{body}"

    # ------------------------------------------------------------------ tabs
    def _overview(self, p, key, e):
        m, tp = p["meta"], p["three_point"]
        prog = C.stage_progress(p)
        d = C.days_left(m.get("deadline", ""))
        due = ("" if d is None else
               f"<div class='sub'>{d} days to the target date</div>" if d >= 0
               else f"<div class='sub' style='color:var(--red)'>{-d} days past "
                    "the target date</div>")
        out = [f"<h2>Status</h2><div class='card' style='display:flex;gap:14px;"
               f"align-items:center'>{_ring(overall_progress(p), 64)}<div>"
               f"{_pill(p)}<div style='margin-top:6px'>{E(m.get('journal') or 'No journal yet')}"
               f"</div>{due}<div class='sub'>Edited {ago(e['mtime'])}</div>"
               f"</div></div>"]
        back = f"paper?id={_q(key)}&tab=overview"
        if self.editing:
            out.append("<h2>Details</h2><div class='group'>")
            for f, empty in (("meta.status", ""), ("meta.journal", "none yet"),
                             ("meta.deadline", "none yet"),
                             ("meta.working_title", "none yet"),
                             ("meta.authors", "none yet"),
                             ("meta.affiliations", "none yet"),
                             ("meta.notes", "none")):
                out.append(self._erow(key, f, FIELDS[f][0], m.get(f[5:], ""),
                                      back, empty=empty,
                                      plain=(f == "meta.notes")))
            out.append(self._toggle_row(key, "archived", "", "Archived",
                                        bool(m.get("archived")), back))
            out.append("</div>")
        elif m.get("authors"):
            out.append(f"<h2>Authors</h2><div class='card small'>{E(m['authors'])}"
                       + (f"<div class='muted'>{E(m['affiliations'])}</div>"
                          if m.get("affiliations") else "") + "</div>")
        out.append("<h2>3-Point Analysis</h2><div class='group'>")
        for lab, k, col in (("Value", "value", "var(--orange)"),
                            ("Trick", "trick", "var(--blue)"),
                            ("Problem", "problem", "var(--red)")):
            out.append(self._erow(key, f"three_point.{k}", lab, tp[k], back,
                                  color=col))
        out.append("</div>")
        ab = M.assembled_abstract(p)
        if ab:
            out.append(f"<h2>Abstract</h2><div class='card small'>"
                       f"{E(L.to_plain(ab) if L.is_latex(p) else ab)}</div>")
        out.append("<h2>Stages</h2><div class='group'>")
        for k, _ in G.STAGES[1:]:
            v = prog.get(k, 0)
            col = "var(--green)" if v >= 0.999 else "var(--blue)"
            out.append(f"<div class='row'><div class='grow'><div style="
                       f"'display:flex;justify-content:space-between'><span>"
                       f"{E(G.stage_title(k))}</span><span class='sub'>"
                       f"{'Done' if v >= 0.999 else str(int(round(v*100)))+'%'}"
                       f"</span></div><div class='bar'><i style='width:"
                       f"{v*100:.0f}%;background:{col}'></i></div></div></div>")
        out.append("</div>")
        return "".join(out)

    def _three_point(self, p, key, e):
        tp = p["three_point"]
        back = f"paper?id={_q(key)}&tab=three_point"
        row = lambda f, **kw: self._erow(key, f, FIELDS[f][0], M.get_path(p, f),
                                         back, **kw)
        out = ["<h2>Find the Value</h2><div class='group'>",
               row("three_point.superiority"), row("three_point.single_word"),
               "</div><h2>3-Point Analysis sheet</h2><div class='group'>"]
        for k, col, kind in (("value", "var(--orange)", "value_kind"),
                             ("trick", "var(--blue)", "trick_kind"),
                             ("problem", "var(--red)", None)):
            n = len(tp[k].strip())
            over = (f" <span style='color:var(--red)'>{n}/80</span>"
                    if n > 80 else "")
            out.append(self._erow(key, f"three_point.{k}",
                                  FIELDS[f"three_point.{k}"][0], tp[k], back,
                                  color=col).replace("</div>", over + "</div>", 1))
            if kind:
                out.append(row(f"three_point.{kind}", empty="not chosen"))
        out.append("</div><h2>Solved Problem = opposite of the Value</h2>"
                   "<div class='group'>")
        out.append(row("three_point.problem_negated"))
        out.append(row("three_point.problem_positive"))
        out.append("</div>")
        if self.editing:
            out.append("<div class='btns'>")
            for op, lab in (("fill_d", "D = 'No' + Value"),
                            ("e_to_c", "Use E as Problem")):
                out.append("<form method='post' action='tp' style='flex:1'>"
                           + _hidden(id=key, op=op, back=back)
                           + f"<button class='btn' type='submit' style='width:"
                           f"100%'>{E(lab)}</button></form>")
            out.append("</div>")
        hints = C.three_point_hints(p)
        col = {"ok": "var(--green)", "warn": "var(--orange)",
               "info": "var(--muted)", "fail": "var(--red)"}
        out.append("<h2>3-Point check sheet</h2><div class='group'>")
        checks = tp.get("checks", {})
        for k, lab in M.THREE_POINT_CHECKS:
            lvl, msg = hints.get(k, ("info", ""))
            r = self._toggle_row(key, "tp", k, lab, bool(checks.get(k)), back)
            if msg:
                r = r.replace(f"{E(lab)}</div>",
                              f"{E(lab)}<div class='sub' style='color:{col[lvl]}'>"
                              f"{C.LEVEL_ICON[lvl]} {E(msg)}</div></div>", 1)
            out.append(r)
        out.append("</div><h2>Snapshots</h2>")
        if self.editing:
            out.append("<form method='post' action='tp'>" + _hidden(
                id=key, op="snapshot", back=back)
                + "<div class='field'><input type='text' name='note' "
                "placeholder='Note for this snapshot (optional)' "
                "autocomplete='off'></div><div class='btns'><button class="
                "'btn' type='submit'>Save snapshot of Value, Trick, Problem"
                "</button></div></form><h2></h2>")
        hist = tp.get("history", [])
        if hist:
            out.append("<div class='group'>")
            for i in range(len(hist) - 1, -1, -1):
                h = hist[i]
                inner = (f"<div class='grow'><div class='sub'>{E(h.get('time', ''))}"
                         f"{(', ' + E(h['note'])) if h.get('note') else ''}</div>"
                         f"<div class='small'><b style='color:var(--orange)'>V</b> "
                         f"{E(h['value'])}<br><b style='color:var(--blue)'>T</b> "
                         f"{E(h['trick'])}<br><b style='color:var(--red)'>P</b> "
                         f"{E(h['problem'])}</div></div>")
                if self.editing:
                    out.append(
                        "<form method='post' action='tp' data-confirm='Replace "
                        "the current Value, Trick and Problem with this "
                        "snapshot?'>" + _hidden(id=key, op="restore", i=i,
                                                t=h.get("time", ""), back=back)
                        + f"<button class='row' type='submit' style='align-items:"
                        f"flex-start'>{inner}<span class='sub' style='color:"
                        "var(--blue)'>Restore</span></button></form>")
                else:
                    out.append(f"<div class='row'>{inner}</div>")
            out.append("</div>")
        elif not self.editing:
            out.append("<div class='card muted'>No snapshots yet.</div>")
        return "".join(out)

    def _logic(self, p, key, e):
        lg = p["logic"]

        def box(x, y, title, text, fill, edge):
            t = E(text or "—")
            return (f"<g><rect x='{x}' y='{y}' width='150' height='74' rx='14' "
                    f"fill='{fill}' stroke='{edge}' stroke-width='1.5'/>"
                    f"<text x='{x+75}' y='{y+18}' text-anchor='middle' "
                    f"font-size='10' font-weight='700' fill='{edge}'>{title}</text>"
                    f"<foreignObject x='{x+6}' y='{y+24}' width='138' height='48'>"
                    f"<div xmlns='http://www.w3.org/1999/xhtml' style='font:12px/1.25 "
                    f"-apple-system,Arial;text-align:center;color:#1C1C1E'>{t}</div>"
                    f"</foreignObject></g>")
        ys = [20, 120, 220]
        left = [("CAUSE", lg["cause"]), ("EFFECT", lg["effect"]),
                ("PROBLEM", lg["reality"] or lg["problem"])]
        right = [("TRICK", lg["trick"]), ("ANTIEFFECT", lg["antieffect"]),
                 ("VALUE", lg["value"] or lg["expectation"])]
        svg = ["<svg viewBox='0 0 360 310' width='100%'>"]
        for (t, s), y in zip(left, ys):
            svg.append(box(4, y, t, s, "#FFF1F0", "#FF3B30"))
        for (t, s), y in zip(right, ys):
            svg.append(box(206, y, t, s, "#EAF9EE", "#248A3D"))
        for x in (79, 281):
            for y0, y1 in ((94, 120), (194, 220)):
                svg.append(f"<line x1='{x}' y1='{y0+2}' x2='{x}' y2='{y1-3}' "
                           "stroke='#8E8E93' stroke-width='2' marker-end='url(#a)'/>")
        for y, lab in zip(ys, ["replaced by", "opposite", "Aha!"]):
            svg.append(f"<line x1='156' y1='{y+37}' x2='204' y2='{y+37}' "
                       "stroke='#007AFF' stroke-width='2' stroke-dasharray='4 3'/>"
                       f"<text x='180' y='{y+30}' text-anchor='middle' "
                       f"font-size='9' fill='#007AFF'>{lab}</text>")
        svg.append("<defs><marker id='a' markerWidth='8' markerHeight='8' "
                   "refX='4' refY='4' orient='auto'><path d='M0,0 L8,4 L0,8 z' "
                   "fill='#8E8E93'/></marker></defs>")
        svg.append(f"<text x='180' y='306' text-anchor='middle' font-size='10' "
                   f"fill='#8E8E93'>Reality (left) and your proposal (right)</text>")
        svg.append("</svg>")
        title = M.chosen_title(p)
        extra = (f"<h2>Title</h2><div class='card'>{E(title)}</div>" if title else "")
        c = p["conventional"]
        if c.get("first_author"):
            extra += (f"<h2>Most relevant work</h2><div class='card small'>"
                      f"{E(c['first_author'])}, {E(c['venue'])} {E(c['date'])}"
                      f"<div class='muted'>{E(c.get('problem', ''))}</div></div>")
        if self.editing:
            back = f"paper?id={_q(key)}&tab=logic"
            extra = "<h2>Title</h2><div class='group'>" + "".join(
                self._erow(key, f, FIELDS[f][0], M.get_path(p, f), back)
                for f in ("title.chosen", "title.F", "title.G")) + "</div>"
            extra += "<h2>Boxes</h2><div class='group'>" + "".join(
                self._erow(key, f"logic.{k}", FIELDS[f"logic.{k}"][0], lg[k],
                           back, color=col)
                for k, col in (("cause", "var(--red)"),
                               ("effect", "var(--red)"),
                               ("reality", "var(--red)"),
                               ("trick", "#248A3D"),
                               ("antieffect", "#248A3D"),
                               ("value", "#248A3D"))) + "</div>"
            if c.get("first_author"):
                extra += (f"<h2>Most relevant work</h2><div class='card small'>"
                          f"{E(c['first_author'])}, {E(c['venue'])} {E(c['date'])}"
                          f"<div class='muted'>{E(c.get('problem', ''))}</div></div>")
        return (f"<h2>Logical structure</h2><div class='card'>{''.join(svg)}"
                f"</div>{extra}")

    def _slides(self, p, key, e):
        out = ["<h2>Slide plan</h2><div class='group'>"]
        for i, s in enumerate(p["slides"], 1):
            role = M.SLIDE_ROLES.get(s["role"], M.SLIDE_ROLES["other"])[0]
            col = {"done": "var(--green)", "draft": "var(--orange)"}.get(
                s["status"], "var(--muted)")
            bullets = "".join(f"<li>{E(b.strip().lstrip('-*• '))}</li>"
                              for b in s["content"].splitlines() if b.strip())
            tag = "a" if self.editing else "div"
            href = (f" href='slide?id={_q(key)}&s={s['id']}'" if self.editing
                    else "")
            out.append(f"<{tag} class='row' style='align-items:flex-start'{href}>"
                       f"<div style='font-weight:700;min-width:24px'>{i}</div>"
                       f"<div class='grow'><div style='font-weight:600'>"
                       f"{E(s['title'])}</div><div class='sub'>{E(role)} "
                       f"<span style='color:{col}'>{E(s['status'])}</span></div>"
                       + (f"<div style='margin-top:4px'>{E(s['message'])}</div>"
                          if s["message"] else "")
                       + (f"<ul class='small' style='margin:6px 0 0 -18px'>"
                          f"{bullets}</ul>" if bullets else "") + "</div>"
                       + ("<span class='chev'>›</span>" if self.editing else "")
                       + f"</{tag}>")
        out.append("</div>")
        if self.editing:
            out.append("<form method='post' action='slide'>" + _hidden(
                id=key, op="add", back=f"paper?id={_q(key)}&tab=slides")
                + "<div class='btns'><button class='btn' type='submit'>Add "
                "slide</button></div></form>")
        return "".join(out)

    def _figures(self, p, key, e):
        if not p["figures"]:
            return "<div class='card muted'>No figures yet.</div>"
        out = []
        for i, f in enumerate(p["figures"], 1):
            img = ""
            if f.get("file") and os.path.isfile(f["file"]):
                img = (f"<img src='file/figure/{_q(key)}/{i}' "
                       "style='width:100%;border-radius:8px;background:#fff'>")
            elif f.get("file"):
                img = f"<div class='ph'>{E(os.path.basename(f['file']))} not found</div>"
            else:
                img = "<div class='ph'>No file chosen yet</div>"
            n = sum(1 for k, _ in M.FIGURE_CHECKS if f["checks"].get(k))
            if self.editing:
                back = f"paper?id={_q(key)}&tab=figures"
                out.append(f"<h2>Fig. {i}</h2><div class='card'>{img}</div>"
                           "<div class='group' style='margin-top:8px'>"
                           + "".join(self._erow(
                               key, f"figures/{f['id']}/{k}",
                               ITEM_FIELDS["figures"][1][k][0], f.get(k, ""),
                               back) for k in ("title", "message",
                                               "description"))
                           + f"<div class='row'><div class='grow sub'>Check "
                           f"sheet {n}/{len(M.FIGURE_CHECKS)} (on the "
                           "computer)</div></div></div>")
                continue
            out.append(f"<h2>Fig. {i}</h2><div class='card'>{img}"
                       f"<div style='margin-top:8px;font-weight:600'>{E(f['title'])}</div>"
                       + (f"<div class='small'>{E(f['message'])}</div>"
                          if f["message"] else "")
                       + f"<div class='sub'>Check sheet {n}/{len(M.FIGURE_CHECKS)}"
                       f"{(', ' + E(f['chart_type'])) if f['chart_type'] else ''}"
                       f"</div></div>")
        return "".join(out)

    def _review(self, p, key, e):
        res = C.run_all_checks(p)
        order = {"fail": 0, "warn": 1, "info": 2, "ok": 3}
        res.sort(key=lambda r: order[r[1]])
        col = {"fail": "var(--red)", "warn": "var(--orange)",
               "info": "var(--muted)", "ok": "var(--green)"}
        cnt = {k: sum(1 for r in res if r[1] == k) for k in order}
        out = [f"<div class='card small'>{cnt['fail']} problem(s), "
               f"{cnt['warn']} warning(s), {cnt['info']} note(s)</div>",
               "<h2>Findings</h2><div class='group'>"]
        for st, lv, msg in res:
            out.append(f"<div class='row' style='align-items:flex-start'>"
                       f"<span style='color:{col[lv]};font-weight:700'>"
                       f"{C.LEVEL_ICON[lv]}</span><div class='grow'><div "
                       f"class='sub'>{E(G.stage_title(st))}</div>{E(msg)}"
                       f"</div></div>")
        out.append("</div>")
        back = f"paper?id={_q(key)}&tab=review"
        checks = p["review"].get("checks", {})
        out.append("<h2>Reviewer's eye</h2><div class='group'>")
        for k, lab in M.REVIEWER_CHECKS:
            out.append(self._toggle_row(key, "review", k, lab,
                                        bool(checks.get(k)), back))
        out.append("</div><h2>Before submitting</h2><div class='group'>")
        for i, it in enumerate(p["submission"]["checklist"]):
            out.append(self._toggle_row(key, "submission", str(i), it["item"],
                                        bool(it.get("done")), back,
                                        extra={"item": it["item"]}))
        out.append("</div>")
        return "".join(out)

    # ------------------------------------------------------------------ paper
    def _manuscript(self, p, key, e):
        latex = L.is_latex(p)
        tpl = p["meta"].get("latex_template") or "revtex-aps"
        st = PV.STYLES.get(tpl, PV.STYLES["article"])
        secs = [s for s in p["sections"] if s["key"] != "abstract"]
        abs_sec = M.section(p, "abstract")
        abstract = (abs_sec["text"] if abs_sec and abs_sec["text"].strip()
                    else M.assembled_abstract(p))
        blocks = {s["key"]: PV.parse_blocks(s["text"], latex) for s in secs}
        # numbering, the way LaTeX does it
        fig_no, eq_no, sec_no, placed, n_fig, n_eq = {}, {}, {}, set(), 0, 0
        for n, s in enumerate(secs, 1):
            sec_no[f"sec:{s['key']}"] = n
            for kind, d in blocks[s["key"]]:
                if kind == "fig":
                    n_fig += 1
                    d["no"] = n_fig
                    if d["label"]:
                        fig_no[d["label"]] = n_fig
                        mm = re.match(r"fig:(\d+)$", d["label"])
                        if mm:
                            placed.add(int(mm.group(1)))
                elif kind == "eq" and d["numbered"]:
                    n_eq += 1
                    d["no"] = n_eq
                    if d["label"]:
                        eq_no[d["label"]] = n_eq
        tail = []
        for i, f in enumerate(p["figures"], 1):
            if latex and i in placed:
                continue
            n_fig += 1
            fig_no[f"fig:{i}"] = n_fig
            tail.append((n_fig, i, f))
        cites = {}
        if latex:
            text = abstract + "\n" + "\n".join(s["text"] for s in secs)
            for k in L.cite_keys(re.sub(r"(?<!\\)%[^\n]*", "", text)):
                cites.setdefault(k, len(cites) + 1)
        bib = {b["key"]: b for b in L.bib_entries(p)}

        def inline(text):
            if not latex:
                return E(re.sub(r"\s*\n\s*", " ", text))
            text = re.sub(r"(?<!\\)%[^\n]*", "", text)
            text = re.sub(r"\s*\n\s*", " ", text)
            out, pos = [], 0
            for m in PV.Preview._INLINE.finditer(text):
                out.append(E(PV.Preview._clean(None, text[pos:m.start()])))
                pos = m.end()
                g = m.lastgroup
                if g == "math":
                    img = math_img(m.group("m"))
                    out.append(img or ("\\(" + E(PV._math_src(m.group("m")))
                                       + "\\)"))
                elif g == "cite":
                    keys = [k.strip() for k in m.group("ck").split(",") if k.strip()]
                    if any(k not in bib for k in keys):
                        out.append("<span class='bad'>[?]</span>")
                    else:
                        nums = PV._compress([cites[k] for k in keys if k in cites])
                        out.append(f"<sup>{nums}</sup>" if st["sup"] else f"[{nums}]")
                elif g == "ref":
                    k = m.group("rk").strip()
                    if k in fig_no:
                        out.append(str(fig_no[k]))
                    elif k in eq_no:
                        out.append(f"({eq_no[k]})" if m.group("rt") == "eq"
                                   else str(eq_no[k]))
                    elif k in sec_no:
                        out.append(PV._roman(sec_no[k]) if st["head"] ==
                                   "roman_upper" else str(sec_no[k]))
                    else:
                        out.append("<span class='bad'>??</span>")
                elif g == "SI":
                    out.append(E(f"{m.group('sv')} {PV._unit(m.group('su'))}"))
                elif g == "si":
                    out.append(E(PV._unit(m.group("sx"))))
                elif g == "num":
                    out.append(E(m.group("nv")))
                elif g == "it":
                    out.append(f"<i>{E(PV.Preview._clean(None, m.group('itx')))}</i>")
                elif g == "bf":
                    out.append(f"<b>{E(PV.Preview._clean(None, m.group('bfx')))}</b>")
                elif g == "sup":
                    out.append(f"<sup>{E(m.group('supx'))}</sup>")
                elif g == "sub":
                    out.append(f"<sub>{E(m.group('subx'))}</sub>")
            out.append(E(PV.Preview._clean(None, text[pos:])))
            return "".join(out)

        def figure(no, idx, caption, raw_file):
            src = ""
            if idx is not None:
                f = p["figures"][idx - 1]
                if f.get("file") and os.path.isfile(f["file"]):
                    src = f"file/figure/{_q(key)}/{idx}"
            if src:
                img = f"<img src='{src}' style='max-height:320px'>"
            else:
                img = (f"<div class='ph'>Figure {no}"
                       f"{': ' + E(os.path.basename(raw_file)) if raw_file else ''}"
                       "</div>")
            lab = st["fig"] + f" {no}." if st["fig"] != "Figure" else f"Figure {no}:"
            return (f"<figure>{img}<figcaption><b>{lab}</b> {inline(caption)}"
                    "</figcaption></figure>")

        def fig_index(label, file):
            mm = re.match(r"fig:(\d+)$", label or "")
            if mm and int(mm.group(1)) <= len(p["figures"]):
                return int(mm.group(1))
            base = os.path.basename(file or "")
            for i, f in enumerate(p["figures"], 1):
                if base and os.path.basename(f.get("file", "")) in (
                        base, base + ".png", base + ".pdf", base + ".jpg"):
                    return i
            return None

        authors = [a.strip() for a in (p["meta"].get("authors") or "").split(",")
                   if a.strip()]
        write = []
        if self.editing:
            back = f"paper?id={_q(key)}&tab=manuscript"
            write.append("<h2>Write</h2><div class='group'>")
            for s in p["sections"]:
                n = C.word_count(s["text"])
                href = (f"edit?id={_q(key)}&f={_q('sections/' + s['key'] + '/text')}"
                        f"&back={_q(back)}")
                write.append(f"<a class='row' href='{href}'><div class='grow'>"
                             f"{E(s['heading'])}</div><span class='sub'>"
                             f"{n} words</span><span class='chev'>›</span></a>")
            write.append("</div><h2>Abstract pieces (stage 5)</h2>"
                         "<div class='group'>")
            for k in ("topic", "trick_effect", "trick_details", "evaluation"):
                write.append(self._erow(key, f"abstract.{k}",
                                        FIELDS[f"abstract.{k}"][0],
                                        p["abstract"].get(k, ""), back))
            write.append("</div><h2>Preview</h2>")
        out = write + ["<div class='paper'>",
               f"<h3>{inline(M.chosen_title(p) or 'Untitled paper')}</h3>",
               f"<div class='au'>{E(', '.join(authors))}</div>",
               f"<div class='af'>{E(p['meta'].get('affiliations', ''))}</div>",
               f"<div class='abs'>{inline(abstract) or '<i>No abstract yet</i>'}</div>"]
        for n, s in enumerate(secs, 1):
            head = (f"{PV._roman(n)}. {E(s['heading'].upper())}"
                    if st["head"] == "roman_upper" else f"{n}. {E(s['heading'])}")
            align = "center" if st["head"] == "roman_upper" else "left"
            out.append(f"<h4 style='text-align:{align}'>{head}</h4>")
            for kind, d in blocks[s["key"]]:
                if kind == "para":
                    out.append(f"<p>{inline(d)}</p>")
                elif kind == "eq":
                    for j, line in enumerate(d["lines"]):
                        num = (f"&emsp;({d['no']})" if d["numbered"] and
                               j == len(d["lines"]) - 1 else "")
                        img = math_img(line, display=True)
                        if img:
                            out.append(f"<div class='eq'>{img}{num}</div>")
                        else:
                            tag = (f" \\qquad ({d['no']})" if num else "")
                            out.append(f"<div class='eq'>\\[{E(PV._math_src(line))}"
                                       f"{tag}\\]</div>")
                else:
                    out.append(figure(d["no"], fig_index(d["label"], d["file"]),
                                      d["caption"], d["file"]))
            if not blocks[s["key"]]:
                out.append("<p class='muted'><i>(empty section)</i></p>")
        for no, idx, f in tail:
            out.append(figure(no, idx, f.get("title", ""), f.get("file", "")))
        if cites:
            out.append("<h4>References</h4><div class='refs'>")
            for k, no in sorted(cites.items(), key=lambda x: x[1]):
                b = bib.get(k)
                if not b:
                    out.append(f"<div>[{no}] <span class='bad'>{E(k)} not in "
                               "the .bib</span></div>")
                    continue
                vol = f" {b['volume']}" if b.get("volume") else ""
                pg = f", {b['pages'].replace('--', chr(8211))}" if b.get("pages") else ""
                yr = f" ({b['year']})" if b.get("year") else ""
                out.append(f"<div>[{no}] {E(PV._authors_short(b['author']))}, "
                           f"<i>{E(b['title'])}</i>, {E(b['journal'])}{vol}{pg}{yr}.</div>")
            out.append("</div>")
        out.append("</div>")
        return "".join(out)
