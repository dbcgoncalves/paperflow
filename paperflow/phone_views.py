"""PaperFlow's pages for the iPhone view (see phone.py).

Read-only: everything is read from the paper files in the library folder
(saved automatically by the app), never from the open windows, so the
phone always sees a consistent, saved state.
"""
from __future__ import annotations

import base64
import html
import io
import math
import os
import re
import urllib.parse
from pathlib import Path

from . import checks as C
from . import guide as G
from . import latex as L
from . import model as M
from . import preview as PV
from .library import (ACTIVE, SUBMITTED, ago, category, library_dir,
                      overall_progress, scan, status_colors)

E = html.escape
TABS = [("overview", "Status"), ("logic", "Logic"), ("slides", "Slides"),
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


class PaperFlowPhone:
    """Provider for phone.PhoneServer."""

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
        if not papers:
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
        if m.get("authors"):
            out.append(f"<h2>Authors</h2><div class='card small'>{E(m['authors'])}"
                       + (f"<div class='muted'>{E(m['affiliations'])}</div>"
                          if m.get("affiliations") else "") + "</div>")
        out.append("<h2>3-Point Analysis</h2><div class='group'>")
        for lab, k, col in (("Value", "value", "var(--orange)"),
                            ("Trick", "trick", "var(--blue)"),
                            ("Problem", "problem", "var(--red)")):
            out.append(f"<div class='row'><div class='grow'><div class='sub' "
                       f"style='color:{col};font-weight:600'>{lab}</div>"
                       f"{E(tp[k]) or '<span class=muted>not yet</span>'}</div></div>")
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
            out.append(f"<div class='row' style='align-items:flex-start'>"
                       f"<div style='font-weight:700;min-width:24px'>{i}</div>"
                       f"<div class='grow'><div style='font-weight:600'>"
                       f"{E(s['title'])}</div><div class='sub'>{E(role)} "
                       f"<span style='color:{col}'>{E(s['status'])}</span></div>"
                       + (f"<div style='margin-top:4px'>{E(s['message'])}</div>"
                          if s["message"] else "")
                       + (f"<ul class='small' style='margin:6px 0 0 -18px'>"
                          f"{bullets}</ul>" if bullets else "") + "</div></div>")
        out.append("</div>")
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
        out = ["<div class='paper'>",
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
