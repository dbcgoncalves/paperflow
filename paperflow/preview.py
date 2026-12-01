"""Live manuscript preview: the paper as it will look in print.

Renders title, authors, abstract, numbered sections, equations, figures
(with their images), captions, citations and the reference list, in the
style of the chosen journal template. In LaTeX mode, maths is rendered
with Matplotlib (if installed) and \\cite / \\ref are resolved the way
LaTeX would number them; anything unresolved shows as a red "??".
Plain-text papers are previewed with the same page layout.
"""
from __future__ import annotations

import base64
import io
import os
import re
import threading
import tkinter as tk
import tkinter.font as tkfont

from . import latex as L
from . import model as M
from .widgets import COL, SCALE, AutoScrollbar, WrapLabel

# --------------------------------------------------------------------------
# fonts and maths
# --------------------------------------------------------------------------
_FONTS: list = []
_MATH_CACHE: dict = {}
_MPL = {"state": "unknown"}           # unknown | loading | ok | missing


def _init_fonts(root):
    if _FONTS:
        return
    fams = set(tkfont.families(root))
    fam = next((f for f in ("Arial", "Helvetica", "Helvetica Neue",
                            "Liberation Sans", "Arimo", "DejaVu Sans")
                if f in fams), "Arial")
    spec = {"title": (19, "bold", "roman"), "author": (12, "normal", "roman"),
            "aff": (10.5, "normal", "italic"), "abs": (11, "normal", "roman"),
            "h1": (12, "bold", "roman"), "body": (12.5, "normal", "roman"),
            "it": (12.5, "normal", "italic"), "bf": (12.5, "bold", "roman"),
            "cap": (10.5, "normal", "roman"), "capb": (10.5, "bold", "roman"),
            "ref": (10.5, "normal", "roman"), "sup": (8.5, "normal", "roman"),
            "ph": (10, "normal", "italic")}
    for name, (size, w, sl) in spec.items():
        _FONTS.append(tkfont.Font(root, name="PV." + name, family=fam,
                                  size=round(size * SCALE), weight=w, slant=sl))


def _load_mpl_async():
    if _MPL["state"] != "unknown":
        return
    _MPL["state"] = "loading"

    def work():
        try:
            import matplotlib
            from matplotlib import font_manager
            try:  # maths in Arial, to match the text
                font_manager.findfont("Arial", fallback_to_default=False)
                matplotlib.rcParams.update({
                    "mathtext.fontset": "custom", "mathtext.rm": "Arial",
                    "mathtext.it": "Arial:italic", "mathtext.bf": "Arial:bold",
                    "mathtext.sf": "Arial"})
            except ValueError:  # no Arial: closest built-in sans-serif maths
                matplotlib.rcParams["mathtext.fontset"] = "dejavusans"
            from matplotlib.mathtext import math_to_image  # noqa: F401
            _MPL["state"] = "ok"
        except Exception:  # noqa: BLE001
            _MPL["state"] = "missing"
    threading.Thread(target=work, daemon=True).start()


_UNITS = {"milli": "m", "micro": "\u00b5", "nano": "n", "pico": "p",
          "kilo": "k", "mega": "M", "giga": "G", "tesla": "T",
          "oersted": "Oe", "gauss": "G", "ohm": "\u03a9", "volt": "V",
          "ampere": "A", "kelvin": "K", "second": "s", "metre": "m",
          "meter": "m", "percent": "%", "degree": "\u00b0", "hertz": "Hz",
          "watt": "W", "joule": "J", "emu": "emu", "per": "/", "square": "",
          "squared": "\u00b2", "cubed": "\u00b3", "celsius": "\u00b0C",
          "degreeCelsius": "\u00b0C", "angstrom": "\u00c5", "nm": "nm"}


def _unit(u: str) -> str:
    u = re.sub(r"\\([A-Za-z]+)", lambda m: _UNITS.get(m.group(1), m.group(1)), u)
    return u.replace("{", "").replace("}", "").replace("~", " ").strip()


def _math_src(expr: str) -> str:
    """siunitx and text commands that mathtext does not know."""
    e = re.sub(r"\\(?:SI|qty)\{([^}]*)\}\{([^}]*)\}",
               lambda m: f"{m.group(1)}\\,\\mathrm{{{_unit(m.group(2))}}}", expr)
    e = re.sub(r"\\(?:si|unit)\{([^}]*)\}",
               lambda m: f"\\mathrm{{{_unit(m.group(1))}}}", e)
    e = re.sub(r"\\num\{([^}]*)\}", r"\1", e)
    e = re.sub(r"\\(?:text|textrm|textnormal|mbox)\{", r"\\mathrm{", e)
    e = e.replace("\\left", "").replace("\\right", "").replace("&", "")
    return e.replace("\\nonumber", "").replace("\\notag", "")


def math_image(expr: str, size_pt: float, dpi: float, color: str):
    """PhotoImage of a formula, or None if Matplotlib cannot render it."""
    if _MPL["state"] != "ok":
        return None
    key = (expr, size_pt, dpi, color)
    if key in _MATH_CACHE:
        return _MATH_CACHE[key]
    try:
        from matplotlib.font_manager import FontProperties
        from matplotlib.mathtext import math_to_image
        buf = io.BytesIO()
        math_to_image(f"${_math_src(expr)}$", buf, prop=FontProperties(
            size=size_pt), dpi=dpi, format="png", color=color)
        img = tk.PhotoImage(data=base64.b64encode(buf.getvalue()))
    except Exception:  # noqa: BLE001
        img = None
    _MATH_CACHE[key] = img
    return img


# --------------------------------------------------------------------------
# parsing
# --------------------------------------------------------------------------
def _braced(s: str, start: int) -> tuple[str, int]:
    """Content of the {...} group that opens at s[start]; returns (text, end)."""
    depth, i = 0, start
    while i < len(s):
        if s[i] == "{" and (i == 0 or s[i - 1] != "\\"):
            depth += 1
        elif s[i] == "}" and s[i - 1] != "\\":
            depth -= 1
            if depth == 0:
                return s[start + 1:i], i + 1
        i += 1
    return s[start + 1:], len(s)


def _cmd_arg(s: str, cmd: str) -> str:
    m = re.search(r"\\" + cmd + r"\*?(?:\[[^\]]*\])?\{", s)
    return _braced(s, m.end() - 1)[0] if m else ""


_BLOCK = re.compile(
    r"\\begin\{figure\*?\}(?P<fig>.*?)\\end\{figure\*?\}"
    r"|\\begin\{(?P<env>equation\*?|align\*?|eqnarray\*?)\}(?P<eq>.*?)"
    r"\\end\{(?P=env)\}"
    r"|\\\[(?P<dm>.*?)\\\]|\$\$(?P<dm2>.*?)\$\$", re.S)


def parse_blocks(text: str, latex: bool) -> list[tuple]:
    """Paragraphs, figures and display equations, in order."""
    if not latex:
        return [("para", t.strip()) for t in re.split(r"\n\s*\n", text or "")
                if t.strip()]
    text = re.sub(r"(?<!\\)%[^\n]*", "", text or "")
    out, pos = [], 0

    def paras(chunk):
        for t in re.split(r"\n\s*\n", chunk):
            if t.strip():
                out.append(("para", t.strip()))
    for m in _BLOCK.finditer(text):
        paras(text[pos:m.start()])
        pos = m.end()
        if m.group("fig") is not None:
            body = m.group("fig")
            lab = _cmd_arg(body, "label")
            out.append(("fig", {"caption": _cmd_arg(body, "caption"),
                                "label": lab,
                                "file": _cmd_arg(body, "includegraphics")}))
        else:
            env = m.group("env") or ""
            body = m.group("eq") if m.group("eq") is not None else \
                (m.group("dm") if m.group("dm") is not None else m.group("dm2"))
            lab = _cmd_arg(body, "label")
            body = re.sub(r"\\label\{[^}]*\}", "", body)
            numbered = env in ("equation", "align", "eqnarray")
            lines = [l.strip() for l in re.split(r"\\\\", body) if l.strip()]
            out.append(("eq", {"lines": lines or [body.strip()],
                               "numbered": numbered, "label": lab}))
    paras(text[pos:])
    return out


def _roman(n: int) -> str:
    vals = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, r in vals:
        while n >= v:
            out += r
            n -= v
    return out


def _compress(nums: list[int]) -> str:
    nums = sorted(set(nums))
    parts, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        parts.append(f"{nums[i]}\u2013{nums[j]}" if j - i >= 2 else
                     ",".join(str(n) for n in nums[i:j + 1]))
        i = j + 1
    return ",".join(parts)


def _authors_short(a: str) -> str:
    names = []
    for n in [x.strip() for x in a.split(" and ") if x.strip()]:
        if "," in n:
            last, first = [x.strip() for x in n.split(",", 1)]
        else:
            bits = n.split()
            last, first = bits[-1], " ".join(bits[:-1])
        ini = " ".join(w[0] + "." for w in re.split(r"[\s\-]+", first) if w)
        names.append(f"{ini} {last}".strip())
    if len(names) > 4:
        return names[0] + " et al."
    return ", ".join(names[:-1]) + (" and " if len(names) > 1 else "") + \
        (names[-1] if names else "")


# --------------------------------------------------------------------------
# widget
# --------------------------------------------------------------------------
STYLES = {
    "revtex-aps": dict(head="roman_upper", fig="FIG.", sup=False),
    "revtex-aip": dict(head="roman_upper", fig="FIG.", sup=True),
    "ieee": dict(head="roman_upper", fig="Fig.", sup=False),
    "elsevier": dict(head="arabic", fig="Figure", sup=False),
    "article": dict(head="arabic", fig="Figure", sup=False),
}


class Preview(tk.Frame):
    def __init__(self, parent, show_header=True):
        super().__init__(parent, bg=COL["bg"])
        _init_fonts(self)
        _load_mpl_async()
        self._job = None
        self._images: list = []
        self._p = None
        self._want = None
        if show_header:
            bar = tk.Frame(self, bg=COL["bg"])
            bar.pack(fill="x", pady=(0, 6))
            tk.Label(bar, text="Preview", bg=COL["bg"], fg=COL["text"],
                     font="PF.body_b").pack(side="left")
            self.status = tk.Label(bar, text="", bg=COL["bg"],
                                   fg=COL["tertiary"], font="PF.caption")
            self.status.pack(side="right")
        else:
            self.status = tk.Label(self)
        page = tk.Frame(self, bg="#FFFFFF", highlightthickness=1,
                        highlightbackground=COL["separator"])
        page.pack(fill="both", expand=True)
        self.text = tk.Text(page, wrap="word", bd=0, highlightthickness=0,
                            bg="#FFFFFF", fg="#111111", padx=44, pady=34,
                            cursor="arrow", font="PV.body", spacing2=2,
                            width=40)
        sb = AutoScrollbar(page, command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        self.text.pack(fill="both", expand=True)
        self.text.bind("<Key>", lambda e: "break" if e.keysym not in (
            "Up", "Down", "Prior", "Next", "Home", "End", "c", "C") else None)
        self.text.bind("<Configure>", lambda e: self._resized(e.width))
        self._width = 0
        t = self.text
        t.tag_configure("title", font="PV.title", justify="center",
                        spacing3=8)
        t.tag_configure("author", font="PV.author", justify="center",
                        spacing3=2)
        t.tag_configure("aff", font="PV.aff", justify="center", spacing3=16)
        t.tag_configure("abs", font="PV.abs", lmargin1=28, lmargin2=28,
                        rmargin=28, spacing3=16)
        t.tag_configure("h1c", font="PV.h1", justify="center", spacing1=16,
                        spacing3=8)
        t.tag_configure("h1l", font="PV.h1", spacing1=16, spacing3=8)
        t.tag_configure("para", font="PV.body", lmargin1=18, spacing3=6)
        t.tag_configure("it", font="PV.it")
        t.tag_configure("bf", font="PV.bf")
        t.tag_configure("sup", font="PV.sup", offset=5)
        t.tag_configure("sub", font="PV.sup", offset=-3)
        t.tag_configure("bad", foreground=COL["red"])
        t.tag_configure("mathfb", font="PV.it")
        t.tag_configure("eq", justify="center", spacing1=6, spacing3=6)
        t.tag_configure("fig", justify="center", spacing1=10, spacing3=4)
        t.tag_configure("cap", font="PV.cap", lmargin1=24, lmargin2=24,
                        rmargin=24, spacing3=14)
        t.tag_configure("capb", font="PV.capb")
        t.tag_configure("ph", font="PV.ph", foreground=COL["muted"],
                        justify="center", spacing1=24, spacing3=24)
        t.tag_configure("empty", font="PV.ph", foreground=COL["tertiary"])
        t.tag_configure("refs", font="PV.ref", lmargin1=0, lmargin2=26,
                        spacing3=3)
        t.tag_configure("refh", font="PV.h1", spacing1=18, spacing3=8)
        t.configure(state="disabled")

    # ------------------------------------------------------------ public
    def schedule(self, p: dict, delay: int = 450):
        self._p = p
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(delay, self._render_now)

    def see_section(self, key: str):
        self._want = key
        try:
            self.text.yview(f"sec_{key}")
        except tk.TclError:
            pass

    # ------------------------------------------------------------ internals
    def _resized(self, w):
        pad = max(16, min(44, w // 14))
        if int(self.text.cget("padx")) != pad:
            self.text.configure(padx=pad)
        if abs(w - self._width) > 40 and self._p is not None:
            self._width = w
            self.schedule(self._p, 200)

    def _render_now(self):
        self._job = None
        if _MPL["state"] == "loading" and self._p and L.is_latex(self._p):
            # wait for Matplotlib (maths) to load
            self._job = self.after(300, self._render_now)
            return
        try:
            first = self.text.yview()[0]
            self.render(self._p)
            want = getattr(self, "_want", None)
            if want:
                self._want = None
                self.text.yview(f"sec_{want}")
            else:
                self.text.yview_moveto(first)
        except tk.TclError:
            pass

    def render(self, p: dict):
        t = self.text
        t.configure(state="normal")
        t.delete("1.0", "end")
        self._images = []
        latex = L.is_latex(p)
        tpl = p["meta"].get("latex_template") or "revtex-aps"
        st = STYLES.get(tpl, STYLES["article"])
        self._latex, self._st = latex, st
        self._unresolved = 0
        dpi = self.winfo_fpixels("1i")
        self._dpi = dpi

        # ---------- structure and numbering (LaTeX order) ----------
        abs_sec = M.section(p, "abstract")
        abstract = (abs_sec["text"] if abs_sec and abs_sec["text"].strip()
                    else M.assembled_abstract(p))
        secs = [s for s in p["sections"] if s["key"] != "abstract"]
        blocks = {s["key"]: parse_blocks(s["text"], latex) for s in secs}
        figs = p["figures"]
        self._fig_no, self._eq_no, self._sec_no = {}, {}, {}
        fig_counter = eq_counter = 0
        placed = set()
        for n, s in enumerate(secs, 1):
            self._sec_no[f"sec:{s['key']}"] = n
            for kind, data in blocks[s["key"]]:
                if kind == "fig":
                    fig_counter += 1
                    if data["label"]:
                        self._fig_no[data["label"]] = fig_counter
                        mm = re.match(r"fig:(\d+)$", data["label"])
                        if mm:
                            placed.add(int(mm.group(1)))
                    data["no"] = fig_counter
                elif kind == "eq" and data["numbered"]:
                    eq_counter += len(data["lines"]) \
                        if data["lines"] and len(data["lines"]) > 1 else 1
                    data["no"] = eq_counter
                    if data["label"]:
                        self._eq_no[data["label"]] = eq_counter
        tail = []                      # figures not placed in the text
        for i, f in enumerate(figs, 1):
            if latex and i in placed:
                continue
            fig_counter += 1
            self._fig_no[f"fig:{i}"] = fig_counter
            tail.append((fig_counter, f))
        # citation order
        order_text = abstract + "\n" + "\n".join(
            s["text"] for s in secs) + "\n" + "\n".join(
            f.get("title", "") for f in figs)
        self._cite_no = {}
        if latex:
            for k in L.cite_keys(re.sub(r"(?<!\\)%[^\n]*", "", order_text)):
                self._cite_no.setdefault(k, len(self._cite_no) + 1)
        bib = {e["key"]: e for e in L.bib_entries(p)}
        self._bib = bib

        # ---------- front matter ----------
        t.mark_set("sec_abstract", "1.0")
        t.mark_gravity("sec_abstract", "left")
        self._inline(M.chosen_title(p) or "Untitled paper", ("title",))
        t.insert("end", "\n", ("title",))
        authors = [a.strip() for a in (p["meta"].get("authors") or "")
                   .split(",") if a.strip()]
        if authors:
            t.insert("end", ", ".join(authors[:-1]) + (" and " if len(
                authors) > 1 else "") + authors[-1] + "\n", ("author",))
        if p["meta"].get("affiliations"):
            t.insert("end", p["meta"]["affiliations"] + "\n", ("aff",))
        else:
            t.insert("end", "\n", ("aff",))
        if tpl in ("elsevier", "article", "ieee"):
            t.insert("end", "Abstract" + ("\u2014" if tpl == "ieee" else "\n"),
                     ("abs", "bf"))
        self._inline(abstract or "(no abstract yet)", ("abs",))
        t.insert("end", "\n", ("abs",))

        # ---------- body ----------
        for n, s in enumerate(secs, 1):
            mark = f"sec_{s['key']}"
            t.mark_set(mark, "end-1c")
            t.mark_gravity(mark, "left")
            head = s["heading"]
            if st["head"] == "roman_upper":
                t.insert("end", f"{_roman(n)}. {head.upper()}\n", ("h1c",))
            else:
                t.insert("end", f"{n}. {head}\n", ("h1l",))
            if not blocks[s["key"]]:
                t.insert("end", "(empty section)\n", ("para", "empty"))
            for kind, data in blocks[s["key"]]:
                if kind == "para":
                    self._inline(data, ("para",))
                    t.insert("end", "\n", ("para",))
                elif kind == "eq":
                    self._equation(data)
                else:
                    self._figure(data["no"], data["caption"], data["file"],
                                 raw=True)
        for no, f in tail:
            self._figure(no, f.get("title", ""), f.get("file", ""),
                         raw=False)

        # ---------- references ----------
        if self._cite_no:
            t.insert("end", "References\n", ("refh",))
            for k, no in sorted(self._cite_no.items(), key=lambda x: x[1]):
                e = bib.get(k)
                if not e:
                    t.insert("end", f"[{no}] ", ("refs",))
                    t.insert("end", f"{k}: not in the .bib file\n",
                             ("refs", "bad"))
                    continue
                vol = f" {e['volume']}" if e.get("volume") else ""
                pages = f", {e['pages'].replace('--', chr(8211))}" if \
                    e.get("pages") else ""
                yr = f" ({e['year']})" if e.get("year") else ""
                t.insert("end", f"[{no}] {_authors_short(e['author'])}, ",
                         ("refs",))
                t.insert("end", e["title"], ("refs", "it"))
                t.insert("end", f", {e['journal']}{vol}{pages}{yr}.\n",
                         ("refs",))
        t.configure(state="disabled")

        # ---------- status ----------
        bits = [L.TEMPLATE_LABEL.get(tpl, tpl).split("(")[0].strip() + " style",
                "LaTeX" if latex else "plain text"]
        if latex and _MPL["state"] == "missing":
            bits.append("maths as text (install matplotlib)")
        if self._unresolved:
            bits.append(f"{self._unresolved} unresolved")
        self.status.configure(text=", ".join(bits),
                              fg=COL["red"] if self._unresolved
                              else COL["tertiary"])

    # ------------------------------------------------------------ pieces
    def _ins(self, text, tags):
        self.text.insert("end", text, tags)

    def _bad(self, text, tags):
        self._unresolved += 1
        self._ins(text, tuple(tags) + ("bad",))

    _INLINE = re.compile(
        r"(?P<math>(?<!\\)\$(?P<m>[^$]+?)(?<!\\)\$)"
        r"|(?P<cite>\\cite[pt]?\*?(?:\[[^\]]*\])?\{(?P<ck>[^}]*)\})"
        r"|(?P<ref>\\(?P<rt>eq|auto)?ref\{(?P<rk>[^}]*)\})"
        r"|(?P<SI>\\(?:SI|qty)\{(?P<sv>[^}]*)\}\{(?P<su>[^}]*)\})"
        r"|(?P<si>\\(?:si|unit)\{(?P<sx>[^}]*)\})"
        r"|(?P<num>\\num\{(?P<nv>[^}]*)\})"
        r"|(?P<it>\\(?:textit|emph)\{(?P<itx>[^}]*)\})"
        r"|(?P<bf>\\textbf\{(?P<bfx>[^}]*)\})"
        r"|(?P<sup>\\textsuperscript\{(?P<supx>[^}]*)\})"
        r"|(?P<sub>\\textsubscript\{(?P<subx>[^}]*)\})"
        r"|(?P<label>\\label\{[^}]*\})")

    def _clean(self, s: str) -> str:
        s = s.replace("---", "\u2014").replace("--", "\u2013")
        s = s.replace("``", "\u201c").replace("''", "\u201d")
        s = s.replace("\\\\", "\n").replace("~", "\u00a0")
        s = re.sub(r"\\([%&_$#{}])", r"\1", s)
        s = s.replace("\\,", "\u2009").replace("\\ ", " ")
        s = re.sub(r"\\([A-Za-z]+)\*?",
                   lambda m: L._SYMBOLS.get(m.group(1), ""), s)
        return re.sub(r"(?<!\\)[{}]", "", s)

    def _inline(self, text: str, tags: tuple):
        if not self._latex:
            self._ins(re.sub(r"[ \t]*\n[ \t]*", " ", text), tags)
            return
        text = re.sub(r"(?<!\\)%[^\n]*", "", text)
        text = re.sub(r"\s*\n\s*", " ", text)
        pos = 0
        for m in self._INLINE.finditer(text):
            if m.start() > pos:
                self._ins(self._clean(text[pos:m.start()]), tags)
            pos = m.end()
            g = m.lastgroup
            if g == "math":
                self._math(m.group("m"), tags)
            elif g == "cite":
                keys = [k.strip() for k in m.group("ck").split(",") if k.strip()]
                nums = [self._cite_no.get(k) for k in keys]
                missing = [k for k in keys if k not in self._bib]
                txt = _compress([n for n in nums if n])
                if missing:
                    self._bad("[?]", tags)
                elif self._st["sup"]:
                    self._ins(txt, tuple(tags) + ("sup",))
                else:
                    self._ins(f"[{txt}]", tags)
            elif g == "ref":
                k = m.group("rk").strip()
                if k in self._fig_no:
                    self._ins(str(self._fig_no[k]), tags)
                elif k in self._eq_no:
                    v = self._eq_no[k]
                    self._ins(f"({v})" if m.group("rt") == "eq" else str(v), tags)
                elif k in self._sec_no:
                    v = self._sec_no[k]
                    self._ins(_roman(v) if self._st["head"] == "roman_upper"
                              else str(v), tags)
                else:
                    self._bad("??", tags)
            elif g == "SI":
                self._ins(f"{m.group('sv')}\u00a0{_unit(m.group('su'))}", tags)
            elif g == "si":
                self._ins(_unit(m.group("sx")), tags)
            elif g == "num":
                self._ins(m.group("nv"), tags)
            elif g == "it":
                self._inline_styled(m.group("itx"), tags, "it")
            elif g == "bf":
                self._inline_styled(m.group("bfx"), tags, "bf")
            elif g == "sup":
                self._ins(self._clean(m.group("supx")), tuple(tags) + ("sup",))
            elif g == "sub":
                self._ins(self._clean(m.group("subx")), tuple(tags) + ("sub",))
        if pos < len(text):
            self._ins(self._clean(text[pos:]), tags)

    def _inline_styled(self, text, tags, style):
        self._ins(self._clean(text), tuple(tags) + (style,))

    def _font_pt(self, tags) -> float:
        name = {"title": "PV.title", "abs": "PV.abs", "cap": "PV.cap",
                "refs": "PV.ref"}.get(tags[0] if tags else "", "PV.body")
        return abs(tkfont.nametofont(name).actual("size"))

    def _math(self, expr, tags, display=False):
        size = self._font_pt(tags) * (1.1 if display else 1.0)
        img = math_image(expr, size, self._dpi, "#111111")
        if img is None:
            self._ins(L.to_plain(f"${expr}$"), tuple(tags) + ("mathfb",))
            return
        self._images.append(img)
        self.text.image_create("end", image=img, align="center", padx=1)
        if tags:
            self.text.tag_add(tags[0], "end-2c", "end-1c")

    def _equation(self, data):
        t = self.text
        for i, line in enumerate(data["lines"]):
            img = math_image(line, self._font_pt(("para",)) * 1.1, self._dpi,
                             "#111111")
            if img is None:
                t.insert("end", L.to_plain(f"${line}$"), ("eq", "mathfb"))
            else:
                self._images.append(img)
                t.image_create("end", image=img, align="center")
                t.tag_add("eq", "end-2c", "end-1c")
            if data["numbered"] and i == len(data["lines"]) - 1:
                t.insert("end", f"\u2003\u2003({data['no']})", ("eq",))
            t.insert("end", "\n", ("eq",))

    def _figure(self, no, caption, file, raw):
        t = self.text
        path = self._resolve_fig(file)
        img = self._load_image(path) if path else None
        if img is not None:
            self._images.append(img)
            t.image_create("end", image=img, align="center")
            t.tag_add("fig", "end-2c", "end-1c")
            t.insert("end", "\n", ("fig",))
        else:
            why = ("no file chosen (stage 8)" if not file else
                   f"{os.path.basename(file)}: preview needs PNG/JPG"
                   if path else f"{os.path.basename(file)} not found")
            t.insert("end", f"\u25A2  Figure {no}: {why}\n", ("fig", "ph"))
        t.insert("end", f"{self._st['fig']} {no}. " if self._st["fig"] != "Figure"
                 else f"Figure {no}: ", ("cap", "capb"))
        if raw or self._latex:
            self._inline(caption or "", ("cap",))
        else:
            self._ins(caption or "", ("cap",))
        t.insert("end", "\n", ("cap",))

    def _resolve_fig(self, file: str) -> str:
        """Map 'figures/x.png' (Overleaf path) back to the file on disk."""
        if not file:
            return ""
        if os.path.exists(file):
            return file
        base = os.path.basename(file)
        for f in (self._p or {}).get("figures", []):
            if f.get("file") and os.path.basename(f["file"]) in (
                    base, base + ".png", base + ".pdf", base + ".jpg"):
                return f["file"] if os.path.exists(f["file"]) else ""
        return ""

    def _load_image(self, path):
        maxw = max(220, min(560, self.text.winfo_width() - 140))
        ext = path.lower().rsplit(".", 1)[-1]
        try:
            from PIL import Image, ImageTk
            im = Image.open(path)
            im.thumbnail((maxw, min(340, int(maxw * 0.75))))
            return ImageTk.PhotoImage(im)
        except Exception:  # noqa: BLE001  (no Pillow, or a PDF/EPS)
            if ext not in ("png", "gif"):
                return None
            try:
                img = tk.PhotoImage(file=path)
                k = max(1, -(-img.width() // maxw), -(-img.height() // 340))
                return img.subsample(k) if k > 1 else img
            except tk.TclError:
                return None


class PreviewWindow(tk.Toplevel):
    """Floating preview of the whole manuscript (live)."""

    def __init__(self, project_window):
        super().__init__(project_window)
        self.pw = project_window
        self.title("Preview: " + M.display_title(project_window.model))
        self.geometry("760x900")
        self.configure(bg=COL["bg"])
        self.preview = Preview(self)
        self.preview.pack(fill="both", expand=True, padx=16, pady=14)
        WrapLabel(self, "Updates as you type. The final layout is decided by "
                  "LaTeX/Overleaf; this shows content, numbering and "
                  "references.", bg=COL["bg"], fg=COL["tertiary"],
                  font="PF.caption").pack(fill="x", padx=16, pady=(0, 10))
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.preview.schedule(project_window.model, 50)

    def update_from(self, p):
        self.preview.schedule(p)

    def close(self):
        self.pw.preview_window = None
        self.destroy()
