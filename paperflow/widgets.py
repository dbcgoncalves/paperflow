"""Apple-style widget kit for Tkinter.

Everything visual lives here: the colour palette, the system font, and
custom canvas-drawn controls (rounded cards and fields, capsule buttons,
popup menus, checkboxes, segmented controls, progress rings). All input
widgets share a get / set / on_change / set_enabled interface.
"""
from __future__ import annotations

import sys
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

from . import checks as C

IS_MAC = sys.platform == "darwin"

# --------------------------------------------------------------------------
# palette (macOS light appearance)
# --------------------------------------------------------------------------
COL = dict(
    bg="#F5F5F7", card="#FFFFFF", text="#1D1D1F", muted="#6E6E73",
    tertiary="#8E8E93", separator="#E5E5EA", border="#D2D2D7",
    field="#FFFFFF", field_off="#F2F2F5", fill="#E8E8ED", fill_hover="#DCDCE1",
    accent="#007AFF", accent_dark="#0062CC", accent_soft="#E5F0FF",
    side="#EBEBEF", side_hover="#DEDEE3", side_sel="#007AFF", side_fg="#1D1D1F",
    ok="#248A3D", warn="#B25F00", fail="#D70015", info="#6E6E73",
    green="#34C759", orange="#FF9500", red="#FF3B30", yellow="#FFCC00",
    teal="#30B0C7", mint="#00C7BE", indigo="#5856D6", purple="#AF52DE",
    pink="#FF2D55", brown="#A2845E", gray="#8E8E93",
    guide="#EAF2FE", select="#B3D7FF",
)
LEVEL_COLOR = {"ok": COL["ok"], "warn": COL["warn"], "fail": COL["fail"],
               "info": COL["info"]}

# named fonts, created by init_theme(); refer to them by name ("PF.body")
_SIZES = {  # macOS point sizes; scaled down elsewhere (Tk uses 72 dpi on Mac)
    "largetitle": (26, "bold"), "title2": (19, "bold"), "title3": (15, "normal"),
    "headline": (14, "bold"), "body": (13, "normal"), "body_b": (13, "bold"),
    "callout": (12, "normal"), "caption": (11, "normal"),
    "caption_b": (11, "bold"), "text": (13, "normal"), "text_l": (15, "normal"),
    "icon": (12, "bold"), "caption_i": (11, "italic"),
}
SCALE = 1.0 if IS_MAC else 0.8
_FONTS: list = []


def _pick_family(root) -> tuple[str, str]:
    fams = set(tkfont.families(root))
    if IS_MAC:
        text = next((f for f in ("SF Pro Text", "SF Pro", ".AppleSystemUIFont",
                                 "Helvetica Neue") if f in fams),
                    tkfont.nametofont("TkDefaultFont").actual("family"))
        disp = "SF Pro Display" if "SF Pro Display" in fams else text
        return text, disp
    for f in ("Inter", "Segoe UI Variable Text", "Segoe UI", "SF Pro Text",
              "Helvetica Neue", "Cantarell", "Ubuntu", "Noto Sans",
              "DejaVu Sans"):
        if f in fams:
            disp = {"Segoe UI Variable Text": "Segoe UI Variable Display",
                    "Inter": "Inter Display"}.get(f, f)
            return f, disp if disp in fams else f
    fam = tkfont.nametofont("TkDefaultFont").actual("family")
    return fam, fam


def init_theme(root):
    text_fam, disp_fam = _pick_family(root)
    for name, (size, weight) in _SIZES.items():
        fam = disp_fam if name in ("largetitle", "title2") else text_fam
        slant = "italic" if weight == "italic" else "roman"
        weight = "normal" if weight == "italic" else weight
        try:
            f = tkfont.nametofont("PF." + name)
            f.configure(family=fam, size=round(size * SCALE), weight=weight,
                        slant=slant)
        except tk.TclError:
            # keep a reference: Tk deletes a named font with its Python object
            _FONTS.append(tkfont.Font(root, name="PF." + name, family=fam,
                                      size=round(size * SCALE), weight=weight,
                                      slant=slant))
    for n in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        try:
            tkfont.nametofont(n).configure(family=text_fam,
                                           size=round(13 * SCALE))
        except tk.TclError:
            pass

    st = ttk.Style(root)
    if not IS_MAC:  # on macOS keep the native Aqua tree/scrollbars
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure("Vertical.TScrollbar", gripcount=0, borderwidth=0,
                     background="#C7C7CC", troughcolor=COL["card"],
                     bordercolor=COL["card"], lightcolor="#C7C7CC",
                     darkcolor="#C7C7CC", arrowsize=10)
        st.layout("Thin.Vertical.TScrollbar", [(
            "Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
                ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
        st.configure("Thin.Vertical.TScrollbar", gripcount=0, borderwidth=0,
                     background="#C7C7CC", troughcolor=COL["card"],
                     bordercolor=COL["card"], lightcolor="#C7C7CC",
                     darkcolor="#C7C7CC", width=8)
        st.map("Thin.Vertical.TScrollbar",
               background=[("active", "#AEAEB2")])
        st.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        st.configure("Treeview", background=COL["card"],
                     fieldbackground=COL["card"], foreground=COL["text"],
                     borderwidth=0, font="PF.body")
        st.configure("Treeview.Heading", background=COL["card"],
                     foreground=COL["muted"], relief="flat", borderwidth=0,
                     font="PF.caption_b", padding=(6, 4))
        st.map("Treeview.Heading", background=[("active", COL["card"])])
        st.map("Treeview", background=[("selected", COL["accent"])],
               foreground=[("selected", "#FFFFFF")])
        st.configure("TPanedwindow", background=COL["bg"])
        st.configure("Sash", sashthickness=8, gripcount=0,
                     background=COL["bg"], bordercolor=COL["bg"],
                     lightcolor=COL["bg"], darkcolor=COL["bg"])
    row_h = tkfont.nametofont("PF.body").metrics("linespace") + 12
    st.configure("Treeview", rowheight=row_h, font="PF.body")
    st.configure("Treeview.Heading", font="PF.caption_b")
    root.option_add("*Menu.font", "PF.body")
    root.option_add("*Menu.activeBackground", COL["accent"])
    root.option_add("*Menu.activeForeground", "#FFFFFF")
    root.option_add("*Menu.relief", "flat")
    install_wheel(root)


def measure(font: str, text: str) -> int:
    return tkfont.nametofont(font).measure(text)


def linespace(font: str) -> int:
    return tkfont.nametofont(font).metrics("linespace")


def _bg(w) -> str:
    try:
        return w.cget("bg")
    except tk.TclError:
        return COL["bg"]


def round_rect(cv, x1, y1, x2, y2, r, **kw):
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return cv.create_polygon(pts, smooth=True, **kw)


def draw_ring(cv, cx, cy, r, value, track, color, width=3, done_fill=None,
              check="#FFFFFF"):
    """Progress ring; a filled check-circle when complete."""
    if value >= 0.999 and done_fill:
        cv.create_oval(cx - r, cy - r, cx + r, cy + r, fill=done_fill,
                       outline=done_fill)
        s = r * 0.5
        cv.create_line(cx - s, cy, cx - s * 0.25, cy + s * 0.7, cx + s,
                       cy - s * 0.6, fill=check, width=max(1.5, width * 0.7),
                       capstyle="round", joinstyle="round")
        return
    cv.create_oval(cx - r, cy - r, cx + r, cy + r, outline=track, width=width)
    if value > 0.001:
        cv.create_arc(cx - r, cy - r, cx + r, cy + r, start=90,
                      extent=-359.9 * min(value, 1), style="arc",
                      outline=color, width=width)


# --------------------------------------------------------------------------
# containers
# --------------------------------------------------------------------------
class Rounded(tk.Canvas):
    """A canvas that paints a rounded rectangle and hosts ``.inner``.

    Height follows the content; with ``stretch=True`` the content instead
    fills whatever height the geometry manager gives the box.
    """

    def __init__(self, parent, fill=COL["card"], outline="", radius=12,
                 padx=16, pady=14, stretch=False, border=1):
        super().__init__(parent, bg=_bg(parent), highlightthickness=0, bd=0,
                         height=20, width=40)
        self.fill, self._ol, self._olw = fill, outline, border
        self.radius, self.padx, self.pady, self.stretch = radius, padx, pady, stretch
        self.inner = tk.Frame(self, bg=fill)
        self._win = self.create_window(padx, pady, window=self.inner, anchor="nw")
        self.bind("<Configure>", self._on_canvas)
        self.inner.bind("<Configure>", self._on_inner)

    def _on_inner(self, e):
        h = (self.inner.winfo_reqheight() if self.stretch else e.height) \
            + 2 * self.pady
        w = self.inner.winfo_reqwidth() + 2 * self.padx
        if int(float(tk.Canvas.cget(self, "height"))) != h:
            tk.Canvas.configure(self, height=h)
        if int(float(tk.Canvas.cget(self, "width"))) != w:
            tk.Canvas.configure(self, width=w)

    def _on_canvas(self, e):
        self.itemconfigure(self._win, width=max(1, e.width - 2 * self.padx))
        if self.stretch:
            self.itemconfigure(self._win, height=max(1, e.height - 2 * self.pady))
        self._draw(e.width, e.height)

    def _draw(self, w=None, h=None):
        w = w or self.winfo_width()
        h = h or self.winfo_height()
        self.delete("bg")
        round_rect(self, 1, 1, w - 1, h - 1, self.radius, fill=self.fill,
                   outline=self._ol or self.fill, width=self._olw, tags="bg")
        self.tag_lower("bg")

    def set_style(self, fill=None, outline=None, border=None):
        if fill is not None:
            self.fill = fill
            self.inner.configure(bg=fill)
        if outline is not None:
            self._ol = outline
        if border is not None:
            self._olw = border
        self._draw()


class WrapLabel(tk.Label):
    """Label whose text wraps to its current width."""

    def __init__(self, parent, text="", **kw):
        kw.setdefault("bg", _bg(parent))
        kw.setdefault("fg", COL["text"])
        kw.setdefault("justify", "left")
        kw.setdefault("anchor", "w")
        kw.setdefault("font", "PF.body")
        super().__init__(parent, text=text, **kw)
        self.bind("<Configure>", self._wrap)

    def _wrap(self, e):
        wl = max(60, e.width - 8)
        if int(str(self.cget("wraplength")) or 0) != wl:
            self.configure(wraplength=wl)


def card(parent, title: str | None = None, subtitle: str | None = None):
    """A white rounded group, like a System Settings section."""
    box = Rounded(parent, fill=COL["card"], outline=COL["separator"],
                  radius=14, padx=18, pady=14)
    box.pack(fill="x", padx=22, pady=(0, 16))
    inner = box.inner
    if title:
        tk.Label(inner, text=title, bg=COL["card"], fg=COL["text"],
                 font="PF.headline", anchor="w").pack(fill="x")
    if subtitle:
        WrapLabel(inner, subtitle, fg=COL["muted"], bg=COL["card"],
                  font="PF.callout").pack(fill="x", pady=(2, 8))
    elif title:
        tk.Frame(inner, bg=COL["card"], height=6).pack()
    return inner


def guide_box(parent, text: str):
    box = Rounded(parent, fill=COL["guide"], radius=14, padx=18, pady=12)
    box.pack(fill="x", padx=22, pady=(4, 16))
    tk.Label(box.inner, text="✦  Mentor", bg=COL["guide"],
             fg=COL["accent"], font="PF.body_b", anchor="w").pack(fill="x")
    WrapLabel(box.inner, text, bg=COL["guide"], font="PF.callout").pack(
        fill="x", pady=(3, 0))
    return box


# --------------------------------------------------------------------------
# controls
# --------------------------------------------------------------------------
class PillButton(tk.Canvas):
    """Capsule button. kinds: primary | normal | plain | subtle."""

    def __init__(self, parent, text, command=None, kind="normal"):
        self.text, self.command, self.kind = text, command, kind
        self.font = "PF.body_b" if kind == "primary" else "PF.body"
        h = linespace(self.font) + (12 if IS_MAC else 10)
        pad = 8 if kind in ("plain", "subtle") and len(text) <= 2 else 16
        w = measure(self.font, text) + 2 * pad
        super().__init__(parent, width=max(w, h), height=h, bg=_bg(parent),
                         highlightthickness=0, bd=0)
        self._bw, self._bh = max(w, h), h
        self._state, self._hover, self._down = "normal", False, False
        self.bind("<Enter>", lambda e: self._set(hover=True))
        self.bind("<Leave>", lambda e: self._set(hover=False, down=False))
        self.bind("<ButtonPress-1>", lambda e: self._set(down=True))
        self.bind("<ButtonRelease-1>", self._release)
        self._draw()

    def _set(self, hover=None, down=None):
        if hover is not None:
            self._hover = hover
        if down is not None:
            self._down = down
        self._draw()

    def _release(self, e):
        was = self._down
        self._set(down=False)
        inside = 0 <= e.x <= self._bw and 0 <= e.y <= self._bh
        if was and inside and self._state != "disabled" and self.command:
            self.command()

    def _colors(self):
        k, off = self.kind, self._state == "disabled"
        if k == "primary":
            if off:
                return "#A9CFFF", "#FFFFFF"
            return (COL["accent_dark"] if self._down or self._hover
                    else COL["accent"]), "#FFFFFF"
        if k == "normal":
            if off:
                return COL["field_off"], "#C7C7CC"
            return (COL["fill_hover"] if self._down or self._hover
                    else COL["fill"]), COL["text"]
        fg = COL["accent"] if k == "plain" else COL["tertiary"]
        if off:
            return None, "#C7C7CC"
        return (COL["fill"] if self._hover else None), fg

    def _draw(self):
        self.delete("all")
        fill, fg = self._colors()
        if fill:
            round_rect(self, 0.5, 0.5, self._bw - 0.5, self._bh - 0.5,
                       self._bh / 2, fill=fill, outline=fill)
        self.create_text(self._bw / 2, self._bh / 2, text=self.text, fill=fg,
                         font=self.font)

    def configure(self, cnf=None, **kw):
        handled = False
        if "state" in kw:
            self._state = kw.pop("state")
            handled = True
        if "text" in kw:
            self.text = kw.pop("text")
            handled = True
        if handled:
            self._draw()
            if cnf is None and not kw:
                return None
        return tk.Canvas.configure(self, cnf, **kw)

    config = configure

    def cget(self, key):
        if key == "state":
            return self._state
        return tk.Canvas.cget(self, key)


def button(parent, text, command, kind="normal", **_kw):
    return PillButton(parent, text, command,
                      {"small": "normal"}.get(kind, kind))


class FlowRow(tk.Frame):
    """A row of buttons that wraps onto further lines when the panel is too
    narrow, instead of cutting the last buttons off."""

    GAP_X, GAP_Y = 8, 8

    def __init__(self, parent, **kw):
        kw.setdefault("bg", _bg(parent))
        super().__init__(parent, width=1, height=1, **kw)
        self._lastw = 0
        self.bind("<Configure>", self._on_conf)

    def add(self, widget):
        self._lastw = 0
        self.after_idle(self.reflow)
        return widget

    def _on_conf(self, e):
        if e.width != self._lastw:
            self._lastw = e.width
            self.reflow()

    def reflow(self):
        width = max(self.winfo_width(), 1)
        if width <= 1:                         # not laid out yet
            width = sum(c.winfo_reqwidth() + self.GAP_X
                        for c in self.winfo_children())
        x = y = line_h = 0
        for c in self.winfo_children():
            cw, ch = c.winfo_reqwidth(), c.winfo_reqheight()
            if x and x + cw > width:
                x, y = 0, y + line_h + self.GAP_Y
                line_h = 0
            c.place(x=x, y=y)
            x += cw + self.GAP_X
            line_h = max(line_h, ch)
        h = y + line_h
        if int(self.cget("height")) != h:
            self.configure(height=max(h, 1))


def button_row(parent, items, pady=(10, 0)):
    """items: list of (text, command[, kind])"""
    row = FlowRow(parent)
    row.pack(fill="x", pady=pady)
    for it in items:
        kind = it[2] if len(it) > 2 else "normal"
        row.add(button(row, it[0], it[1], kind))
    row.reflow()
    return row


class _Field:
    on_change = None
    _setting = False

    def _emit(self, value):
        if not self._setting and self.on_change:
            self.on_change(value)


def _field_label(parent, text, bg):
    """Bold field title; wraps onto a second line in a narrow panel."""
    return WrapLabel(parent, text, bg=bg, fg=COL["text"], font="PF.body_b")


def _focus_ring(box, widget):
    widget.bind("<FocusIn>", lambda e: box.set_style(outline=COL["accent"],
                                                     border=2), add="+")
    widget.bind("<FocusOut>", lambda e: box.set_style(outline=COL["border"],
                                                      border=1), add="+")


class TextField(tk.Frame, _Field):
    """Multi-line text in a rounded field, with label, hint and counter.

    counter: None | "chars" | "words" | "sentences"
    """

    def __init__(self, parent, label: str = "", hint: str = "", height: int = 3,
                 counter: str | None = None, limit: int | None = None,
                 readonly: bool = False, font=None, stretch: bool = False):
        bg = _bg(parent)
        super().__init__(parent, bg=bg)
        self.counter, self.limit, self.readonly = counter, limit, readonly
        if label or counter:
            top = tk.Frame(self, bg=bg)
            top.pack(fill="x")
        else:
            top = self
        self.count_lbl = tk.Label(top, text="", bg=bg, fg=COL["tertiary"],
                                  font="PF.caption")
        if label or counter:
            self.count_lbl.pack(side="right", anchor="n")
            if label:   # after the counter, so the label is what wraps
                _field_label(top, label, bg).pack(side="left", fill="x",
                                                  expand=True)
        if hint:
            WrapLabel(self, hint, bg=bg, fg=COL["muted"],
                      font="PF.caption").pack(fill="x")
        fill = COL["field_off"] if readonly else COL["field"]
        self.box = Rounded(self, fill=fill, outline=COL["border"], radius=9,
                           padx=9, pady=7, stretch=stretch)
        self.box.pack(fill="both", expand=stretch, pady=(5, 0))
        self.text = tk.Text(self.box.inner, height=height, width=20, wrap="word",
                            undo=True, relief="flat", bd=0,
                            highlightthickness=0, padx=1, pady=1,
                            font=font or "PF.text", bg=fill, fg=COL["text"],
                            insertbackground=COL["accent"],
                            selectbackground=COL["select"],
                            selectforeground=COL["text"], spacing2=2)
        sb = AutoScrollbar(self.box.inner, command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        self.text.pack(side="left", fill="both", expand=True,
                       padx=(0, 10 if IS_MAC else 6))
        self.text.bind("<<Modified>>", self._modified)
        if readonly:
            self.text.configure(state="disabled")
        else:
            _focus_ring(self.box, self.text)

    def _modified(self, _e=None):
        if self.text.edit_modified():
            self.text.edit_modified(False)
            self._update_count()
            self._emit(self.get())

    def _update_count(self):
        if not self.counter:
            return
        t = self.get()
        n = {"chars": len(t.strip()), "words": C.word_count(t),
             "sentences": C.sentence_count(t)}[self.counter]
        lim = f" / {self.limit}" if self.limit else ""
        over = self.limit and n > self.limit
        self.count_lbl.configure(text=f"{n}{lim} {self.counter}",
                                 fg=COL["fail"] if over else COL["tertiary"])

    def get(self) -> str:
        return self.text.get("1.0", "end-1c")

    def set(self, value):
        self._setting = True
        st = self.text.cget("state")
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", value or "")
        self.text.edit_reset()
        self.text.edit_modified(False)
        self.text.configure(state=st)
        self._setting = False
        self._update_count()

    def append(self, s: str):
        cur = self.get()
        sep = "" if not cur or cur.endswith((" ", "\n")) else " "
        self.text.insert("end", sep + s)

    def set_enabled(self, on: bool):
        if self.readonly:
            return
        fill = COL["field"] if on else COL["field_off"]
        self.text.configure(state="normal" if on else "disabled", bg=fill)
        self.box.set_style(fill=fill)


class LineField(tk.Frame, _Field):
    def __init__(self, parent, label: str = "", hint: str = "", width: int = 20,
                 placeholder: str = ""):
        bg = _bg(parent)
        super().__init__(parent, bg=bg)
        if label:
            _field_label(self, label, bg).pack(fill="x")
        if hint:
            WrapLabel(self, hint, bg=bg, fg=COL["muted"],
                      font="PF.caption").pack(fill="x")
        self.box = Rounded(self, fill=COL["field"], outline=COL["border"],
                           radius=8, padx=9, pady=5)
        self.box.pack(fill="x", pady=(5, 0))
        self.var = tk.StringVar()
        self.entry = tk.Entry(self.box.inner, textvariable=self.var,
                              width=width, relief="flat", bd=0,
                              highlightthickness=0, font="PF.body",
                              bg=COL["field"], fg=COL["text"],
                              insertbackground=COL["accent"],
                              selectbackground=COL["select"],
                              selectforeground=COL["text"],
                              disabledbackground=COL["field_off"])
        self.entry.pack(fill="x")
        _focus_ring(self.box, self.entry)
        self.var.trace_add("write", lambda *a: self._emit(self.var.get()))
        if placeholder:
            ph = tk.Label(self.box.inner, text=placeholder, bg=COL["field"],
                          fg=COL["tertiary"], font="PF.body", anchor="w")

            def upd(*_a):
                if self.var.get() or self.entry.focus_get() is self.entry:
                    ph.place_forget()
                else:
                    ph.place(x=0, rely=0.5, anchor="w")
            ph.bind("<Button-1>", lambda e: self.entry.focus_set())
            self.entry.bind("<FocusIn>", upd, add="+")
            self.entry.bind("<FocusOut>", upd, add="+")
            self.var.trace_add("write", upd)
            self.after_idle(upd)

    def get(self):
        return self.var.get()

    def set(self, value):
        self._setting = True
        self.var.set("" if value is None else str(value))
        self._setting = False

    def set_enabled(self, on: bool):
        self.entry.configure(state="normal" if on else "disabled")
        self.box.set_style(fill=COL["field"] if on else COL["field_off"])


class ComboField(tk.Frame, _Field):
    """Pop-up button (macOS NSPopUpButton look). *options*: values or
    (key, display) pairs. With readonly=False the text is also editable."""

    def __init__(self, parent, label: str = "", options=(), readonly=True,
                 width: int = 20):
        bg = _bg(parent)
        super().__init__(parent, bg=bg)
        if label:
            _field_label(self, label, bg).pack(fill="x")
        self.box = Rounded(self, fill=COL["field"], outline=COL["border"],
                           radius=8, padx=9, pady=5)
        self.box.pack(fill="x", pady=(5, 0))
        self.var = tk.StringVar()
        self._readonly, self._enabled = readonly, True
        self.entry = tk.Entry(self.box.inner, textvariable=self.var,
                              width=width, relief="flat", bd=0,
                              highlightthickness=0, font="PF.body",
                              bg=COL["field"], fg=COL["text"],
                              readonlybackground=COL["field"],
                              disabledbackground=COL["field_off"],
                              insertbackground=COL["accent"],
                              state="readonly" if readonly else "normal",
                              cursor="arrow" if readonly else "xterm")
        chev = tk.Canvas(self.box.inner, width=18, height=18, bg=COL["field"],
                         highlightthickness=0)
        round_rect(chev, 0, 0, 18, 18, 5, fill=COL["accent"],
                   outline=COL["accent"])
        chev.create_line(5, 7.5, 9, 4, 13, 7.5, fill="white", width=1.6,
                         capstyle="round", joinstyle="round")
        chev.create_line(5, 10.5, 9, 14, 13, 10.5, fill="white", width=1.6,
                         capstyle="round", joinstyle="round")
        self.chev = chev
        chev.pack(side="right", padx=(6, 0))
        self.entry.pack(side="left", fill="x", expand=True)
        clickers = [chev, self.box] + ([self.entry] if readonly else [])
        for w in clickers:
            w.bind("<Button-1>", self.popup)
        if not readonly:
            _focus_ring(self.box, self.entry)
        self._pairs = []
        self.set_options(options)
        self.var.trace_add("write", lambda *a: self._emit(self.get()))

    def set_options(self, options):
        self._pairs = [(o, o) if not isinstance(o, tuple) else o for o in options]
        self._to_disp = {k: d for k, d in self._pairs}
        self._to_key = {d: k for k, d in self._pairs}

    def popup(self, _e=None):
        if not self._enabled or not self._pairs:
            return "break"
        m = tk.Menu(self, tearoff=0)
        for _, d in self._pairs:
            m.add_radiobutton(label=d, variable=self.var, value=d)
        try:
            m.tk_popup(self.box.winfo_rootx(),
                       self.box.winfo_rooty() + self.box.winfo_height())
        finally:
            m.grab_release()
        return "break"

    def get(self):
        d = self.var.get()
        return self._to_key.get(d, d)

    def set(self, value):
        self._setting = True
        self.var.set(self._to_disp.get(value, value or ""))
        self._setting = False

    def set_enabled(self, on: bool):
        self._enabled = on
        st = ("readonly" if self._readonly else "normal") if on else "disabled"
        self.entry.configure(state=st)
        self.box.set_style(fill=COL["field"] if on else COL["field_off"])


class CheckField(tk.Frame, _Field):
    """Rounded-square checkbox with an optional hint note."""

    def __init__(self, parent, label: str):
        bg = _bg(parent)
        super().__init__(parent, bg=bg)
        self._val, self._enabled = False, True
        s = 17 if IS_MAC else 15
        self.s = s
        self.box = tk.Canvas(self, width=s + 2, height=s + 2, bg=bg,
                             highlightthickness=0)
        self.box.pack(side="left", anchor="n", pady=(2, 0))
        self.lbl = tk.Label(self, text=label, bg=bg, fg=COL["text"],
                            font="PF.body", anchor="w", justify="left")
        self.lbl.pack(side="left", anchor="n", padx=(8, 0))
        self.note = tk.Label(self, text="", bg=bg, fg=COL["muted"],
                             font="PF.caption", anchor="w", justify="left")
        self.note.pack(side="left", padx=(12, 0), fill="x", expand=True,
                       anchor="n", pady=(2, 0))
        self.note.bind("<Configure>", lambda e: self.note.configure(
            wraplength=max(150, e.width - 6)))
        for w in (self.box, self.lbl):
            w.bind("<Button-1>", self._toggle)
        self._draw()

    def _toggle(self, _e=None):
        if not self._enabled:
            return
        self._val = not self._val
        self._draw()
        self._emit(self._val)

    def _draw(self):
        c, s = self.box, self.s
        c.delete("all")
        on_col = COL["accent"] if self._enabled else "#A9CFFF"
        if self._val:
            round_rect(c, 1, 1, s + 1, s + 1, 4.5, fill=on_col, outline=on_col)
            c.create_line(1 + s * 0.25, 1 + s * 0.52, 1 + s * 0.43,
                          1 + s * 0.70, 1 + s * 0.76, 1 + s * 0.32,
                          fill="white", width=2, capstyle="round",
                          joinstyle="round")
        else:
            round_rect(c, 1, 1, s + 1, s + 1, 4.5, fill=COL["field"],
                       outline="#B9B9BF" if self._enabled else COL["separator"])

    def get(self):
        return self._val

    def set(self, value):
        self._val = bool(value)
        self._draw()

    def set_note(self, text: str, level: str = "info"):
        icon = C.LEVEL_ICON.get(level, "")
        self.note.configure(text=f"{icon}  {text}" if text else "",
                            fg=LEVEL_COLOR.get(level, COL["muted"]))

    def set_enabled(self, on: bool):
        self._enabled = on
        self.lbl.configure(fg=COL["text"] if on else COL["tertiary"])
        self._draw()


class RadioField(tk.Frame, _Field):
    """Segmented control."""

    def __init__(self, parent, label: str, options):
        bg = _bg(parent)
        super().__init__(parent, bg=bg)
        if label:
            _field_label(self, label, bg).pack(side="left", padx=(0, 10))
        self.options = list(options)
        self._val, self._enabled = "", True
        self.seg = max(measure("PF.body_b", d) for _, d in self.options) + 28
        self.h = linespace("PF.body") + 10
        self.cv = tk.Canvas(self, width=self.seg * len(self.options) + 4,
                            height=self.h, bg=bg, highlightthickness=0)
        self.cv.pack(side="left")
        self.cv.bind("<Button-1>", self._click)
        self.natural = self.seg
        self.cv.bind("<Configure>", self._fit)
        self._draw()

    def _fit(self, e):
        """Narrow panel: segments shrink to the visible width (the canvas
        keeps asking for its full size, so it grows back by itself)."""
        n = len(self.options)
        avail = self.winfo_width() - self.cv.winfo_x()
        seg = self.natural if avail <= 1 else \
            max(24, min(self.natural, (avail - 4) / n))
        if abs(seg - self.seg) > 0.5:
            self.seg = seg
            self._draw()

    def _click(self, e):
        if not self._enabled:
            return
        i = int((e.x - 2) // self.seg)
        if 0 <= i < len(self.options):
            self._val = self.options[i][0]
            self._draw()
            self._emit(self._val)

    def _draw(self):
        c = self.cv
        c.delete("all")
        W = self.seg * len(self.options) + 4
        round_rect(c, 0, 0, W, self.h, 8, fill=COL["fill"], outline=COL["fill"])
        for i, (k, d) in enumerate(self.options):
            x0 = 2 + i * self.seg
            sel = k == self._val
            if sel:
                round_rect(c, x0, 2, x0 + self.seg, self.h - 2, 6,
                           fill="#FFFFFF", outline="#D1D1D6")
            elif i and self.options[i - 1][0] != self._val:
                c.create_line(x0, 6, x0, self.h - 6, fill="#C7C7CC")
            small = self.seg < self.natural
            c.create_text(x0 + self.seg / 2, self.h / 2, text=d,
                          font=("PF.caption_b" if sel else "PF.caption")
                          if small else ("PF.body_b" if sel else "PF.body"),
                          fill=COL["text"] if self._enabled else COL["tertiary"])

    def get(self):
        return self._val

    def set(self, value):
        self._val = value or ""
        self._draw()

    def set_enabled(self, on: bool):
        self._enabled = on
        self._draw()


# --------------------------------------------------------------------------
# scrolling
# --------------------------------------------------------------------------
def _sb_style():
    return "Vertical.TScrollbar" if IS_MAC else "Thin.Vertical.TScrollbar"


class AutoScrollbar(ttk.Scrollbar):
    """Overlay scrollbar that only appears when there is something to
    scroll (like macOS). Placed over the right edge, so showing or hiding
    it never re-flows the content."""

    def __init__(self, parent, **kw):
        kw.setdefault("style", _sb_style())
        super().__init__(parent, orient="vertical", **kw)
        self._shown = False

    def set(self, lo, hi):
        need = not (float(lo) <= 0.0 and float(hi) >= 1.0)
        if need and not self._shown:
            self.place(relx=1.0, rely=0, relheight=1.0, anchor="ne")
            self.lift()
            self._shown = True
        elif not need and self._shown:
            self.place_forget()
            self._shown = False
        super().set(lo, hi)


class ScrollFrame(tk.Frame):
    """Vertically scrollable container; put children in ``.inner``."""

    def __init__(self, parent, bg=COL["bg"], fill=False):
        """fill=True: the content is stretched to the full height like a
        plain frame, and only scrolls when the window is too short for it
        (a half-screen window)."""
        super().__init__(parent, bg=bg)
        self.fill = fill
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0,
                                yscrollincrement=1)
        self.vsb = AutoScrollbar(self, command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.inner,
                                              anchor="nw")
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self._fit)

    def _fit(self, e=None):
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if self.fill:
            # below FILL_MIN the page scrolls; above, it fits like before
            need = min(self.inner.winfo_reqheight(), self.FILL_MIN)
            self.canvas.itemconfigure(self._win, width=w, height=max(h, need))
            self.canvas.configure(scrollregion=(0, 0, w, max(h, need)))
        else:
            self.canvas.itemconfigure(self._win, width=w)

    # Smooth scrolling: every event only adds to a pixel target; a single
    # ~60 fps loop moves the page part of the way there on each frame. This
    # merges floods of trackpad events into one redraw per frame and turns
    # the discrete steps of a wheel mouse into a short eased glide.
    FILL_MIN = 600       # fill=True: tallest height the content may need
    FRAME_MS = 16
    EASE = 0.35          # fraction of the remaining distance per frame
    LINE_PX = 18         # pixels per Tk 8.6 macOS wheel "line"
    NOTCH_PX = 70        # pixels per wheel-mouse notch

    @classmethod
    def pixels(cls, e):
        if e.num == 4:
            return -cls.NOTCH_PX
        if e.num == 5:
            return cls.NOTCH_PX
        if abs(e.delta) >= 120:
            return -e.delta / 120 * cls.NOTCH_PX
        return -e.delta * cls.LINE_PX

    def can_move(self, px):
        top, bottom = self.canvas.yview()
        return (px < 0 and top > 0.0) or (px > 0 and bottom < 1.0)

    def scroll(self, e):
        if e.num == 4:
            px = -self.NOTCH_PX
        elif e.num == 5:
            px = self.NOTCH_PX
        elif abs(e.delta) >= 120:          # Windows, and Tk 9 everywhere
            px = -e.delta / 120 * self.NOTCH_PX
        else:                              # Tk 8.6 on macOS: small deltas
            px = -e.delta * self.LINE_PX
        self._push(px)

    def scroll_pixels(self, dy):
        """Trackpad (Tk 9 <TouchpadScroll>): deltas are already pixels."""
        self._push(-dy)

    def _push(self, px):
        top, bottom = self.canvas.yview()
        if (top, bottom) == (0.0, 1.0):
            return
        if (px < 0 and top <= 0.0) or (px > 0 and bottom >= 1.0):
            self._pending = 0.0
            return
        p = getattr(self, "_pending", 0.0)
        if p and (p > 0) != (px > 0):      # direction change: drop the rest
            p = 0.0
        self._pending = p + px
        if not getattr(self, "_job", None):
            self._job = self.after(self.FRAME_MS, self._tick)

    def _tick(self):
        self._job = None
        p = self._pending
        step = p * self.EASE
        if abs(step) < 1:
            step = p if abs(p) < 1 else (1 if p > 0 else -1)
        n = int(round(step))
        if n:
            before = self.canvas.yview()
            self.canvas.yview_scroll(n, "units")
            if self.canvas.yview() == before:   # hit the top or bottom
                self._pending = 0.0
                return
        self._pending = p - n
        if abs(self._pending) >= 1:
            self._job = self.after(self.FRAME_MS, self._tick)
        else:
            self._pending = 0.0

    def to_top(self):
        self.canvas.yview_moveto(0)


def install_wheel(root):
    """One global wheel handler: scroll the ScrollFrame under the pointer,
    unless the widget under it scrolls by itself."""
    def handler(e):
        try:
            w = root.winfo_containing(e.x_root, e.y_root)
        except (KeyError, tk.TclError):
            return
        if w is None:
            return
        if isinstance(w, (tk.Text, tk.Listbox, ttk.Treeview)):
            try:
                first, last = w.yview()
                if first > 0 or last < 1:
                    return
            except tk.TclError:
                pass
        px = ScrollFrame.pixels(e)
        node, first = w, None
        while node is not None:
            if isinstance(node, ScrollFrame):
                first = first or node
                if node.can_move(px):
                    node._push(px)
                    return
            node = getattr(node, "master", None)
        if first is not None:
            first._push(px)
    for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        root.bind_all(seq, handler, add="+")

    def touchpad(e):
        # Tk 9: delta packs (dx << 16) | (dy & 0xFFFF), both signed 16-bit
        try:
            w = root.winfo_containing(e.x_root, e.y_root)
        except (KeyError, tk.TclError):
            return
        if w is None or isinstance(w, (tk.Text, tk.Listbox, ttk.Treeview)):
            return
        dy = e.delta & 0xFFFF
        if dy >= 0x8000:
            dy -= 0x10000
        node = w
        while node is not None and dy:
            if isinstance(node, ScrollFrame) and node.can_move(-dy):
                node.scroll_pixels(dy)
                return
            node = getattr(node, "master", None)
    try:
        root.bind_all("<TouchpadScroll>", touchpad, add="+")
    except tk.TclError:
        pass  # Tk 8.6 has no touchpad event; trackpads send <MouseWheel>


# --------------------------------------------------------------------------
# lists
# --------------------------------------------------------------------------
def make_tree(parent, columns, widths, height=8, stretch_col=None):
    box = Rounded(parent, fill=COL["card"], outline=COL["separator"],
                  radius=12, padx=4, pady=8, stretch=True)
    tree = ttk.Treeview(box.inner, columns=[c for c, _ in columns],
                        show="headings", height=height, selectmode="browse")
    ids = [c for c, _ in columns]
    for (cid, head), w in zip(columns, widths):
        tree.heading(cid, text=head, anchor="w")
        tree.column(cid, width=w, stretch=False, anchor="w", minwidth=20)
    total = sum(widths)
    grow = stretch_col if stretch_col in ids else ids[-1]

    def fit(e, last=[0]):
        """Columns always fill the table exactly: narrower panel, every
        column shrinks in proportion; wider, the main column takes the
        extra space. Nothing is cut off on the right."""
        avail = e.width - 2
        if avail < 40 or avail == last[0]:
            return
        last[0] = avail
        if avail >= total:
            for cid, w in zip(ids, widths):
                tree.column(cid, width=w + (avail - total if cid == grow else 0))
            return
        k = avail / total
        new = [max(20, int(w * k)) for w in widths]
        new[ids.index(grow)] += avail - sum(new)
        for cid, w in zip(ids, new):
            tree.column(cid, width=max(20, w))
    tree.bind("<Configure>", fit, add="+")
    sb = AutoScrollbar(box.inner, command=tree.yview)
    tree.configure(yscrollcommand=sb.set)
    tree.pack(side="left", fill="both", expand=True)
    return box, tree


def make_list(parent, height=6):
    box = Rounded(parent, fill=COL["card"], outline=COL["separator"],
                  radius=12, padx=6, pady=6, stretch=True)
    lb = tk.Listbox(box.inner, height=height, activestyle="none", bd=0,
                    highlightthickness=0, relief="flat", font="PF.body",
                    bg=COL["card"], fg=COL["text"],
                    selectbackground=COL["accent"], selectforeground="#FFFFFF",
                    exportselection=False)
    sb = AutoScrollbar(box.inner, command=lb.yview)
    lb.configure(yscrollcommand=sb.set)
    lb.pack(fill="both", expand=True)
    return box, lb


# --------------------------------------------------------------------------
# sidebar row and small badges
# --------------------------------------------------------------------------
class SidebarItem(tk.Canvas):
    """A System Settings-style row: coloured icon, label, progress ring."""

    def __init__(self, parent, text, glyph, color, command):
        h = linespace("PF.body") + 14
        super().__init__(parent, height=h, bg=COL["side"],
                         highlightthickness=0, bd=0)
        self.text, self.glyph, self.color, self.command = text, glyph, color, command
        self.sel, self.hover, self.value, self.h = False, False, 0.0, h
        self.badge = ""
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Button-1>", lambda e: self.command())
        self.bind("<Enter>", lambda e: self._hov(True))
        self.bind("<Leave>", lambda e: self._hov(False))

    def _hov(self, on):
        self.hover = on
        self.draw()

    def update_state(self, sel, value=None, badge=None):
        self.sel = sel
        if value is not None:
            self.value = value
        if badge is not None:
            self.badge = badge
        self.draw()

    def draw(self):
        w, h = self.winfo_width(), self.h
        if w < 10:
            return
        self.delete("all")
        if self.sel:
            round_rect(self, 10, 1, w - 10, h - 1, 8, fill=COL["side_sel"],
                       outline=COL["side_sel"])
        elif self.hover:
            round_rect(self, 10, 1, w - 10, h - 1, 8, fill=COL["side_hover"],
                       outline=COL["side_hover"])
        s, x0, cy = 22, 18, h / 2
        round_rect(self, x0, cy - s / 2, x0 + s, cy + s / 2, 6,
                   fill=self.color, outline="white" if self.sel else self.color)
        self.create_text(x0 + s / 2, cy, text=self.glyph, fill="white",
                         font="PF.icon")
        self.create_text(x0 + s + 10, cy, text=self.text, anchor="w",
                         fill="white" if self.sel else COL["text"],
                         font="PF.body_b" if self.sel else "PF.body")
        if self.badge != "":
            self.create_text(w - 22, cy, text=str(self.badge), anchor="e",
                             fill="white" if self.sel else COL["tertiary"],
                             font="PF.callout")
        elif self.value > 0.001:
            draw_ring(self, w - 28, cy, 6.5, self.value,
                      "#7FB5FF" if self.sel else "#D1D1D6",
                      "white" if self.sel else COL["accent"], width=2.4,
                      done_fill="white" if self.sel else COL["green"],
                      check=COL["accent"] if self.sel else "white")


def pill(parent, text, fg, bg, font="PF.caption_b"):
    """Small rounded status tag."""
    h = linespace(font) + 6
    w = measure(font, text) + 16
    cv = tk.Canvas(parent, width=w, height=h, bg=_bg(parent),
                   highlightthickness=0, bd=0)
    round_rect(cv, 0, 0, w, h, h / 2, fill=bg, outline=bg)
    cv.create_text(w / 2, h / 2, text=text, fill=fg, font=font)
    return cv


# --------------------------------------------------------------------------
# narrow windows (half screen, Split View)
# --------------------------------------------------------------------------
MIN_W, MIN_H = 480, 380      # smallest window size; macOS tiling may go here


SIDEBAR_KEY = "<Control-Command-s>" if IS_MAC else "<Control-Alt-s>"
SIDEBAR_ACCEL = "Ctrl-Command-S" if IS_MAC else "Ctrl+Alt+S"


def remembered_sidebar(name):
    """(hidden, on_user) for Responsive: remembers per window kind whether
    you hid the sidebar, in the app's settings file."""
    from .library import load_settings, save_settings
    key = f"sidebar_hidden_{name}"

    def save(hidden):
        st = load_settings()
        st[key] = bool(hidden)
        save_settings(st)
    return bool(load_settings().get(key)), save


class Responsive:
    """Lets a window with a sidebar work at any width, and lets you hide it.

    The sidebar folds into a thin rail with a menu button (\u2630) when the
    window is narrower than *breakpoint*, or when you hide it yourself with
    the \u2039 button at its top, View > Hide Sidebar or Ctrl-Cmd-S. In a
    wide window the rail button brings it back; in a narrow one it shows
    the sidebar over the content until you pick something. on_mode(narrow)
    is called when the window crosses the breakpoint; on_user(hidden) when
    you hide or show the sidebar yourself (to remember it)."""

    RAIL_W = 44

    def __init__(self, win, side, sep, before, breakpoint=880, on_mode=None,
                 hidden=False, on_user=None):
        self.win, self.side, self.sep, self.before = win, side, sep, before
        self.bp, self.on_mode, self.on_user = breakpoint, on_mode, on_user
        self.width = int(side.cget("width"))
        self.narrow = False
        self.user_hidden = bool(hidden)
        self.collapsed = False
        self.overlay = False
        self.rail = tk.Frame(win, bg=COL["side"], width=self.RAIL_W)
        self.rail.pack_propagate(False)
        self.btn = tk.Label(self.rail, text="\u2630", bg=COL["side"],
                            fg=COL["text"], font="PF.title3", cursor="hand2")
        self.btn.pack(pady=(16, 0))
        self.btn.bind("<Button-1>", lambda e: self.toggle())
        # hide button, top right corner of the sidebar
        self.hide_btn = tk.Label(side, text="\u2039", bg=COL["side"],
                                 fg=COL["muted"], font="PF.title2",
                                 cursor="hand2")
        self.hide_btn.place(relx=1.0, x=-10, y=14, anchor="ne")
        self.hide_btn.bind("<Button-1>", lambda e: self.set_hidden(True))
        self.hide_btn.bind("<Enter>", lambda e: self.hide_btn.configure(
            fg=COL["accent"]))
        self.hide_btn.bind("<Leave>", lambda e: self.hide_btn.configure(
            fg=COL["muted"]))
        self._job = None
        win.bind("<Configure>", self._on_configure, add="+")
        if self.user_hidden:
            self._layout()

    def _on_configure(self, e):
        if e.widget is not self.win:
            return
        if self._job is None:
            self._job = self.win.after(30, self._apply)

    def _apply(self):
        self._job = None
        narrow = self.win.winfo_width() < self.bp
        if narrow != self.narrow:
            self.narrow = narrow
            self._layout()
            if self.on_mode:
                self.on_mode(narrow)

    def _layout(self):
        collapsed = self.narrow or self.user_hidden
        if collapsed == self.collapsed:
            return
        self.collapsed = collapsed
        self.hide_overlay()
        if collapsed:
            self.side.pack_forget()
            self.sep.pack_forget()
            self.rail.pack(side="left", fill="y", before=self.before)
        else:
            self.rail.pack_forget()
            self.side.pack(side="left", fill="y", before=self.before)
            self.sep.pack(side="left", fill="y", before=self.before)

    def set_hidden(self, hidden: bool):
        """Hide or show the sidebar by choice (kept while the window is
        wide; a narrow window always folds it)."""
        self.user_hidden = bool(hidden)
        self._layout()
        if self.on_user:
            self.on_user(self.user_hidden)

    def toggle_hidden(self):
        if self.narrow:
            self.toggle()
        else:
            self.set_hidden(not self.user_hidden)

    def toggle(self):
        if not self.narrow:            # wide window: bring the sidebar back
            self.set_hidden(False)
            return
        if self.overlay:
            self.hide_overlay()
        else:
            self.side.place(x=self.RAIL_W, y=0, relheight=1.0,
                            width=self.width)
            self.side.lift()
            self.overlay = True

    def hide_overlay(self):
        if self.overlay:
            self.side.place_forget()
            self.overlay = False
