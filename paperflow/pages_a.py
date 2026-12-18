"""Stage pages, part A: project, 3-point analysis, logical structure,
title, slides."""
from __future__ import annotations

import datetime as _dt
import os
import tkinter as tk
from tkinter import filedialog, ttk

from . import checks as C
from . import dialogs as messagebox
from . import drafting as D
from . import guide as G
from . import model as M
from .widgets import (COL, LEVEL_COLOR, Rounded, draw_ring, make_list, round_rect, CheckField, ComboField, LineField,
                      RadioField, ScrollFrame, TextField, WrapLabel, button,
                      button_row, card, guide_box, make_tree)


# ==========================================================================
# base classes
# ==========================================================================
def set_if_changed(field, value):
    """Set a field only if it shows something else, so a field being
    typed in keeps its cursor and undo history when the page refreshes."""
    try:
        same = field.get() == value
    except Exception:  # noqa: BLE001
        same = False
    if not same:
        field.set(value)


class Page(tk.Frame):
    key = ""
    scroll = True

    def __init__(self, app, parent):
        super().__init__(parent, bg=COL["bg"])
        self.app = app
        self._bound: list = []
        if self.scroll:
            self.sf = ScrollFrame(self)
            self.sf.pack(fill="both", expand=True)
            self.body = self.sf.inner
        else:
            # fills the window; scrolls only if the window is too short
            self.outer = ScrollFrame(self, fill=True)
            self.outer.pack(fill="both", expand=True)
            self.body = self.outer.inner
        self._header()
        gb = guide_box(self.body, G.SHORT[self.key])
        button(gb.inner, "Read more in The Method  \u203a",
               lambda: self.app.read_method(self.key), "plain").pack(
            anchor="w", pady=(6, 0))
        self.build()

    def _header(self):
        keys = [k for k, _ in G.STAGES]
        i = keys.index(self.key)
        hdr = tk.Frame(self.body, bg=COL["bg"])
        hdr.pack(fill="x", padx=22, pady=(22, 10))
        glyph, color = G.ICONS[self.key]
        ic = tk.Canvas(hdr, width=46, height=46, bg=COL["bg"],
                       highlightthickness=0)
        round_rect(ic, 1, 1, 45, 45, 11, fill=color, outline=color)
        ic.create_text(23, 23, text=glyph, fill="white", font="PF.title2")
        ic.pack(side="left", padx=(0, 14))
        txt = tk.Frame(hdr, bg=COL["bg"])
        phase = G.PHASE_OF.get(self.key, "")
        sub = (f"Step {i} of {len(keys) - 1}, {phase}" if i
               else "Overview")
        tk.Label(txt, text=sub.upper(), bg=COL["bg"], fg=COL["tertiary"],
                 font="PF.caption_b", anchor="w").pack(fill="x")
        tk.Label(txt, text=G.stage_title(self.key), bg=COL["bg"],
                 fg=COL["text"], font="PF.largetitle", anchor="w").pack(fill="x")
        nav = tk.Frame(hdr, bg=COL["bg"])
        nav.pack(side="right")
        if self.key in ("abstract", "intro", "manuscript", "figures",
                        "terminology", "review", "submission", "title"):
            button(nav, "Preview", self.app.open_preview, "plain").pack(
                side="left", padx=(0, 8))
        prev_btn = button(nav, "‹  Back", lambda: self.app.show(keys[i - 1]))
        next_btn = button(nav, "Next  ›", lambda: self.app.show(keys[i + 1]),
                          "primary")
        prev_btn.pack(side="left", padx=(0, 8))
        next_btn.pack(side="left")
        if i == 0:
            prev_btn.configure(state="disabled")
        if i == len(keys) - 1:
            next_btn.configure(state="disabled")
        # packed after the buttons: a narrow window cuts the title, not them
        txt.pack(side="left", fill="x", expand=True)

    @property
    def m(self) -> dict:
        return self.app.model

    def build(self):
        pass

    def fix_sash(self, pane, *fractions):
        """Keep PanedWindow sashes at these fractions of the width, also
        when the window is resized; dragging a sash sets new fractions.
        So every panel keeps its share and none is pushed off the right."""
        fr = list(fractions)
        state = {"w": 0}

        def apply(_e=None):
            w = pane.winfo_width()
            if w > 50 and w != state["w"]:
                state["w"] = w
                for i, f in enumerate(fr):
                    pane.sashpos(i, int(w * f))

        def dragged(_e=None):
            w = pane.winfo_width()
            if w > 50:
                for i in range(len(fr)):
                    try:
                        fr[i] = pane.sashpos(i) / w
                    except tk.TclError:
                        pass
        pane.bind("<Configure>", apply, add="+")
        pane.bind("<ButtonRelease-1>", dragged, add="+")

    def bind_path(self, field, path, after=None):
        def cb(v):
            M.set_path(self.app.model, path, v)
            self.app.changed()
            if after:
                after()
        field.on_change = cb
        self._bound.append((field, path))
        return field

    def refresh(self):
        for f, path in self._bound:
            set_if_changed(f, M.get_path(self.app.model, path))
        self.on_refresh()

    def on_refresh(self):
        pass


class ItemBinder:
    """Binds editor fields to the keys of whichever list item is selected."""

    def __init__(self, app, on_change=None):
        self.app, self.item, self.fields = app, None, []
        self.on_change = on_change

    def bind(self, field, key):
        self.fields.append((field, key))

        def cb(v, k=key):
            if self.item is None:
                return
            M.set_path(self.item, k, v)
            self.app.changed()
            if self.on_change:
                self.on_change(k)
        field.on_change = cb
        return field

    def load(self, item):
        self.item = item
        for f, k in self.fields:
            f.set(M.get_path(item, k) if item is not None else "")
            f.set_enabled(item is not None)

    def reload(self):
        """Show the same item's data again (after a change made on the
        iPhone); unchanged fields keep their cursor and undo history."""
        if self.item is not None:
            for f, k in self.fields:
                set_if_changed(f, M.get_path(self.item, k))


def grid_fields(parent, fields, cols=2):
    f = tk.Frame(parent, bg=parent.cget("bg"))
    f.pack(fill="x")
    for c in range(cols):
        f.columnconfigure(c, weight=1, uniform="g")
    widgets = []
    for i, maker in enumerate(fields):
        w = maker(f)
        w.grid(row=i // cols, column=i % cols, sticky="ew", padx=(0, 12),
               pady=4)
        widgets.append(w)
    return widgets


# ==========================================================================
# Project / dashboard
# ==========================================================================
class DashboardPage(Page):
    key = "dashboard"

    def build(self):
        c = card(self.body, "Project")
        specs = [("working_title", "Working title", ""),
                 ("authors", "Authors (comma separated)", ""),
                 ("affiliations", "Affiliations", ""),
                 ("corresponding", "Corresponding author", ""),
                 ("journal", "Target journal / conference", ""),
                 ("article_type", "Article type", "e.g. Letter, Regular paper"),
                 ("abstract_word_limit", "Abstract word limit", ""),
                 ("word_limit", "Manuscript word limit (optional)", ""),
                 ("deadline", "Target submission date (YYYY-MM-DD)", ""),
                 ]
        ws = grid_fields(c, [lambda p, l=l, h=h: LineField(p, l, h)
                             for _, l, h in specs])
        for w, (k, _, _) in zip(ws, specs):
            self.bind_path(w, f"meta.{k}", after=self.on_refresh)
        st = ComboField(c, "Status", M.STATUS_OPTIONS)
        st.pack(fill="x", pady=4)
        self.bind_path(st, "meta.status")
        notes = TextField(c, "Notes", "Anything you want to keep in mind "
                          "(reviewer comments from a previous submission, "
                          "data still to take, ...).", height=3)
        notes.pack(fill="x", pady=4)
        self.bind_path(notes, "meta.notes")

        self._latex_card()

        pc = card(self.body, "Progress", "Click a stage to open it.")
        top = tk.Frame(pc, bg=COL["card"])
        top.pack(fill="x", pady=(0, 10))
        self.ring = tk.Canvas(top, width=110, height=110, bg=COL["card"],
                              highlightthickness=0)
        self.ring.pack(side="left")
        info = tk.Frame(top, bg=COL["card"])
        info.pack(side="left", fill="x", expand=True, padx=(18, 0))
        self.deadline_lbl = tk.Label(info, text="", bg=COL["card"],
                                     font="PF.title2", anchor="w")
        self.deadline_lbl.pack(fill="x")
        self.next_lbl = WrapLabel(info, "", bg=COL["card"], fg=COL["muted"])
        self.next_lbl.pack(fill="x", pady=(2, 8))
        button_row(info, [("Continue with the next step  \u203a",
                           self.app.go_next, "primary")], pady=(0, 0))
        self.prog_frame = tk.Frame(pc, bg=COL["card"])
        self.prog_frame.pack(fill="x")

        wc = card(self.body, "How the method flows")
        WrapLabel(wc, (
            "1. LOGIC DESIGN - 3-Point Analysis (Value, Trick, Problem), "
            "Logical Structure, Title.\n"
            "2. SLIDE PREPARATION - allocate ~10 slides and prepare them in the "
            "prescribed order; fix the logic by reordering slides.\n"
            "3. PAPER WRITING - abstract (4 pieces), introduction designed "
            "backwards, grow each slide into a section, convert tables to "
            "figures, describe figures.\n"
            "4. REVIEW & SUBMISSION - automatic checks, reviewer's-eye "
            "checklist, co-author feedback, journal checklist, cover letter."),
            bg=COL["card"]).pack(fill="x")

    # ------------------------------------------------------------- LaTeX
    def _latex_card(self):
        from . import latex as L
        c = card(self.body, "LaTeX & Overleaf",
                 "Write in LaTeX ($\\mu_0 H$, \\SI{200}{Oe}, \\cite{key}, "
                 "\\ref{fig:1}) and export a .zip that you upload to Overleaf "
                 "with New Project > Upload Project.")
        mode = RadioField(c, "Text is", [("plain", "Plain text"),
                                         ("latex", "LaTeX")])
        mode.pack(anchor="w", pady=(0, 8))
        mode.on_change = self._set_mode
        self._mode = mode
        tpl = ComboField(c, "Journal template", L.TEMPLATES)
        tpl.pack(fill="x", pady=4)
        self.bind_path(tpl, "meta.latex_template")
        tk.Label(c, text="Bibliography (.bib)", bg=COL["card"], fg=COL["text"],
                 font="PF.body_b", anchor="w").pack(fill="x", pady=(8, 0))
        self.bib_lbl = WrapLabel(c, "", bg=COL["card"], fg=COL["muted"],
                                 font="PF.callout")
        self.bib_lbl.pack(fill="x")
        button_row(c, [("Choose .bib file\u2026", self.choose_bib),
                       ("Paste from Overleaf\u2026", self.paste_bib),
                       ("Remove", self.remove_bib, "subtle")])
        button_row(c, [("Export for Overleaf (.zip)",
                        lambda: self.app.export("overleaf"), "primary"),
                       ("Export main.tex", lambda: self.app.export("tex"))])

    def _set_mode(self, v):
        self.m["meta"]["latex_mode"] = (v == "latex")
        self.app.changed()

    def _refresh_bib(self):
        from . import latex as L
        b = self.m["bib"]
        n = len(L.bib_entries(self.m))
        if not b.get("content", "").strip():
            self.bib_lbl.configure(text="No bibliography attached. In Overleaf: "
                                   "open refs.bib, select all, copy, then "
                                   "'Paste from Overleaf'.")
        else:
            src = (os.path.basename(b["path"]) + " (re-read on every export)"
                   if b.get("path") else "pasted text")
            self.bib_lbl.configure(text=f"{n} references from {src}.")

    def choose_bib(self):
        from tkinter import filedialog
        p = filedialog.askopenfilename(parent=self.winfo_toplevel(),
                                       filetypes=[("BibTeX", "*.bib"),
                                                  ("All", "*.*")])
        if p:
            self.m["bib"]["path"] = p
            from . import latex as L
            L.bib_text(self.m)
            self.app.changed()
            self._refresh_bib()

    def paste_bib(self):
        top = tk.Toplevel(self)
        top.title("Paste the .bib from Overleaf")
        top.configure(bg=COL["bg"])
        top.geometry("640x520")
        top.transient(self.winfo_toplevel())
        tk.Label(top, text="Paste the contents of your .bib file",
                 bg=COL["bg"], font="PF.title3").pack(fill="x", padx=18,
                                                       pady=(16, 6))
        f = TextField(top, height=18, stretch=True, font="PF.callout")
        f.pack(fill="both", expand=True, padx=18)
        f.set(self.m["bib"].get("content", "") if not self.m["bib"].get("path")
              else "")

        def ok():
            self.m["bib"] = {"path": "", "content": f.get()}
            self.app.changed()
            self._refresh_bib()
            top.destroy()
        row = tk.Frame(top, bg=COL["bg"])
        row.pack(fill="x", padx=18, pady=12)
        button(row, "Use this bibliography", ok, "primary").pack(side="right")
        button(row, "Cancel", top.destroy).pack(side="right", padx=8)

    def remove_bib(self):
        self.m["bib"] = {"path": "", "content": ""}
        self.app.changed()
        self._refresh_bib()

    def on_refresh(self):
        self._mode.set("latex" if self.m["meta"].get("latex_mode") else "plain")
        self._refresh_bib()
        for w in self.prog_frame.winfo_children():
            w.destroy()
        prog = C.stage_progress(self.m)
        self.prog_frame.columnconfigure(1, weight=1)
        for i, (key, _) in enumerate(G.STAGES[1:]):
            glyph, color = G.ICONS[key]
            ic = tk.Canvas(self.prog_frame, width=24, height=24,
                           bg=COL["card"], highlightthickness=0)
            round_rect(ic, 1, 1, 23, 23, 6, fill=color, outline=color)
            ic.create_text(12, 12, text=glyph, fill="white", font="PF.icon")
            ic.grid(row=i, column=0, pady=4, sticky="w")
            row = tk.Frame(self.prog_frame, bg=COL["card"])
            row.grid(row=i, column=1, sticky="ew", padx=(10, 0))
            lbl = tk.Label(row, text=G.stage_title(key), bg=COL["card"],
                           fg=COL["text"], font="PF.body", anchor="w",
                           width=24)
            lbl.pack(side="left")
            v = prog.get(key, 0)
            pct = tk.Label(row, text="Done" if v >= 0.999 else
                           f"{int(round(v * 100))}%", bg=COL["card"],
                           fg=COL["ok"] if v >= 0.999 else COL["tertiary"],
                           font="PF.caption_b", width=5, anchor="e")
            pct.pack(side="right")
            cv = tk.Canvas(row, height=10, bg=COL["card"], highlightthickness=0)
            cv.pack(side="left", fill="x", expand=True, padx=12)

            def paint(e, cv=cv, v=v):
                cv.delete("all")
                w = e.width
                cv.create_line(5, 5, w - 5, 5, width=7, capstyle="round",
                               fill=COL["fill"])
                if v > 0.001:
                    cv.create_line(5, 5, 5 + (w - 10) * v, 5, width=7,
                                   capstyle="round",
                                   fill=COL["green"] if v >= 0.999
                                   else COL["accent"])
            cv.bind("<Configure>", paint)
            for w in (ic, lbl, row, cv, pct):
                w.bind("<Button-1>", lambda e, k=key: self.app.show(k))
        vals = [prog.get(k, 0) for k, _ in G.STAGES[1:]]
        overall = sum(vals) / len(vals)
        r = self.ring
        r.delete("all")
        draw_ring(r, 55, 55, 46, overall, COL["fill"], COL["accent"], width=11)
        r.create_text(55, 50, text=f"{int(round(overall * 100))}%",
                      font="PF.title2", fill=COL["text"])
        r.create_text(55, 72, text="overall", font="PF.caption",
                      fill=COL["tertiary"])
        d = C.days_left(self.m["meta"]["deadline"])
        if d is None:
            self.deadline_lbl.configure(text="No target date yet",
                                        fg=COL["text"])
        else:
            self.deadline_lbl.configure(
                text=(f"{d} days to go" if d >= 0 else
                      f"Target date passed {-d} days ago"),
                fg=COL["fail"] if d < 7 else COL["text"])
        nxt = self.app.next_stage()
        self.next_lbl.configure(text="Up next: " + G.stage_title(nxt))


# ==========================================================================
# 3-Point analysis
# ==========================================================================
class ThreePointPage(Page):
    key = "three_point"

    def build(self):
        tp = "three_point"
        c = card(self.body, "Find the Value",
                 "Step 1: identify what is superior compared with the most "
                 "relevant literature. Step 2: ask for ONE word (a noun) that "
                 "is the catch. Step 3: sharpen it by modifying/limiting the "
                 "word, and re-confirm that it is first in the world.")
        f = TextField(c, "Superiority over the most relevant literature",
                      height=2)
        f.pack(fill="x", pady=4)
        self.bind_path(f, f"{tp}.superiority")
        f = LineField(c, "The catch in a single word (noun)")
        f.pack(fill="x", pady=4)
        self.bind_path(f, f"{tp}.single_word")

        c = card(self.body, "3-Point Analysis Sheet",
                 "Noun phrases only. Keep each box small - if it does not fit "
                 "in ~80 characters, find a simpler, more impressive phrase.")
        self.value = TextField(c, "A.  Value  (first / best in the world - "
                               "how does it make users happy?)", height=2,
                               counter="chars", limit=80,
                               font="PF.text_l")
        self.value.pack(fill="x", pady=4)
        self.bind_path(self.value, f"{tp}.value", after=self.update_hints)
        k = ComboField(c, "Kind of Value", G.VALUE_KINDS)
        k.pack(fill="x", pady=(0, 8))
        self.bind_path(k, f"{tp}.value_kind")
        self.trick = TextField(c, "B.  Trick  (the solution that realises the "
                               "Value - your novelty)", height=2,
                               counter="chars", limit=80,
                               font="PF.text_l")
        self.trick.pack(fill="x", pady=4)
        self.bind_path(self.trick, f"{tp}.trick", after=self.update_hints)
        k = ComboField(c, "Kind of Trick", G.TRICK_KINDS)
        k.pack(fill="x", pady=(0, 8))
        self.bind_path(k, f"{tp}.trick_kind")
        self.problem = TextField(c, "C.  Solved Problem  (negative; found in "
                                 "the most relevant conventional work)",
                                 height=2, counter="chars", limit=80,
                                 font="PF.text_l")
        self.problem.pack(fill="x", pady=4)
        self.bind_path(self.problem, f"{tp}.problem", after=self.update_hints)

        c = card(self.body, "Solved Problem = opposite of the Value",
                 "D: write the Value with 'no' or 'not'. E: say the same thing "
                 "without 'no/not' (E may not exist). Use D or E to sharpen C.")
        self.d = TextField(c, "D.  Value + no / not", height=2)
        self.d.pack(fill="x", pady=4)
        self.bind_path(self.d, f"{tp}.problem_negated")
        self.e = TextField(c, "E.  D without no / not (same meaning)", height=2)
        self.e.pack(fill="x", pady=4)
        self.bind_path(self.e, f"{tp}.problem_positive")
        button_row(c, [("D = 'No' + Value", self.fill_d),
                       ("Use E as the Problem (C)", self.e_to_c)])

        c = card(self.body, "3-Point Check Sheet",
                 "Tick each item only when you are convinced. Grey/coloured "
                 "notes are automatic hints.")
        self.checks = {}
        for key, label in M.THREE_POINT_CHECKS:
            cf = CheckField(c, label)
            cf.pack(fill="x", pady=1)
            self.bind_path(cf, f"{tp}.checks.{key}")
            self.checks[key] = cf

        c = card(self.body, "Paired words for Value / Problem",
                 "Good Value/Problem pairs are often antonym pairs. Select a "
                 "row and insert a word.")
        fr, self.pairs = make_tree(c, [("neg", "Problem (negative)"),
                                       ("pos", "Value (positive)")],
                                   [300, 300], height=7)
        fr.pack(fill="x")
        for n, (neg, pos) in enumerate(G.PAIRED_WORDS):
            self.pairs.insert("", "end", iid=str(n), values=(neg, pos))
        button_row(c, [("Insert into Value", lambda: self.insert_pair(1)),
                       ("Insert into Problem", lambda: self.insert_pair(0))])

        c = card(self.body, "Iterations (spiral process)",
                 "The 3 points are improved continuously by going back and "
                 "forth between Value and Problem. Save a snapshot whenever "
                 "you change them, so you can compare or go back.")
        self.note = LineField(c, "Note for this snapshot")
        self.note.pack(fill="x")
        button_row(c, [("Save snapshot", self.snapshot, "primary"),
                       ("Restore selected", self.restore)])
        fr, self.hist = make_tree(c, [("time", "When"), ("value", "Value"),
                                      ("trick", "Trick"),
                                      ("problem", "Problem"), ("note", "Note")],
                                  [130, 200, 200, 200, 150], height=5,
                                  stretch_col="value")
        fr.pack(fill="x", pady=(6, 0))

    # ----------------------------------------------------------------------
    def on_refresh(self):
        self.update_hints()
        self.hist.delete(*self.hist.get_children())
        for i, h in enumerate(reversed(self.m["three_point"]["history"])):
            self.hist.insert("", "end", iid=str(i),
                             values=(h["time"], h["value"], h["trick"],
                                     h["problem"], h.get("note", "")))

    def update_hints(self):
        hints = C.three_point_hints(self.m)
        for key, cf in self.checks.items():
            lvl, msg = hints.get(key, ("info", ""))
            cf.set_note(msg, lvl)

    def fill_d(self):
        v = self.m["three_point"]["value"]
        if not v.strip():
            messagebox.showinfo("PaperFlow", "Write the Value (A) first.")
            return
        self.d.set(D.compose_solved_problem(v))
        self.d._emit(self.d.get())

    def e_to_c(self):
        e = self.m["three_point"]["problem_positive"].strip() or \
            self.m["three_point"]["problem_negated"].strip()
        if e:
            self.problem.set(e)
            self.problem._emit(e)

    def insert_pair(self, idx):
        sel = self.pairs.selection()
        if not sel:
            return
        word = self.pairs.item(sel[0], "values")[idx]
        target = self.value if idx == 1 else self.problem
        target.append(word)

    def snapshot(self):
        tp = self.m["three_point"]
        tp["history"].append({
            "time": _dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "value": tp["value"], "trick": tp["trick"],
            "problem": tp["problem"], "note": self.note.get()})
        self.note.set("")
        self.app.changed()
        self.on_refresh()

    def restore(self):
        sel = self.hist.selection()
        if not sel:
            return
        hist = self.m["three_point"]["history"]
        h = hist[len(hist) - 1 - int(sel[0])]
        if not messagebox.askyesno("Restore", "Replace the current Value, "
                                   "Trick and Problem with this snapshot?"):
            return
        for k in ("value", "trick", "problem"):
            self.m["three_point"][k] = h[k]
        self.app.changed()
        self.refresh()


# ==========================================================================
# Logical structure
# ==========================================================================
class LogicPage(Page):
    key = "logic"

    def build(self):
        c = card(self.body, "Forward & Backward triangles",
                 "Write noun phrases. Left = how things are today; right = "
                 "what your Trick changes.")
        cols = tk.Frame(c, bg=COL["card"])
        cols.pack(fill="x")
        cols.columnconfigure(0, weight=1, uniform="x")
        cols.columnconfigure(1, weight=1, uniform="x")
        left = tk.Frame(cols, bg=COL["card"])
        right = tk.Frame(cols, bg=COL["card"])
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        right.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        tk.Label(left, text="Forward triangle (reality)", bg=COL["card"],
                 fg=COL["red"], font="PF.headline").pack(anchor="w")
        tk.Label(right, text="Backward triangle (your proposal)",
                 bg=COL["card"], fg=COL["ok"],
                 font="PF.headline").pack(anchor="w")
        spec_l = [("expectation", "A. Expectation (the ideal)"),
                  ("cause", "B. Cause (what produces the effect)"),
                  ("effect", "C. Effect"),
                  ("reality", "D. Reality = Problem")]
        spec_r = [("value", "A. Value (ideal, goal)"),
                  ("trick", "B. Trick (replaces the Cause)"),
                  ("antieffect", "C. antiEffect (opposite of the Effect)"),
                  ("problem", "D. Problem (solved)")]
        for parent, spec in ((left, spec_l), (right, spec_r)):
            for k, label in spec:
                f = TextField(parent, label, height=2)
                f.pack(fill="x", pady=3)
                self.bind_path(f, f"logic.{k}", after=self.schedule_draw)
        button_row(c, [("Pre-fill from 3-Point Analysis (empty fields only)",
                        self.prefill)])

        c = card(self.body, "Logical structure diagram",
                 "The Trick replaces the Cause; the antiEffect is the opposite "
                 "of the Effect; the Value is the opposite of the Problem.")
        self.canvas = tk.Canvas(c, height=430, bg=COL["card"],
                                highlightthickness=0)
        self.canvas.pack(fill="x")
        self.canvas.bind("<Configure>", lambda e: self.schedule_draw())
        button_row(c, [("Export diagram (.eps)", self.export_eps),
                       ("Copy as text", self.copy_text)])
        self._draw_job = None

    def on_refresh(self):
        self.schedule_draw()

    def prefill(self):
        tp, lg = self.m["three_point"], self.m["logic"]
        mapping = {"value": tp["value"], "expectation": tp["value"],
                   "trick": tp["trick"], "problem": tp["problem"],
                   "reality": tp["problem"]}
        for k, v in mapping.items():
            if not lg[k].strip() and v:
                lg[k] = v
        self.app.changed()
        self.refresh()

    def schedule_draw(self):
        if self._draw_job:
            self.after_cancel(self._draw_job)
        self._draw_job = self.after(150, self.draw)

    def draw(self):
        self._draw_job = None
        cv = self.canvas
        cv.delete("all")
        W = max(cv.winfo_width(), 640)
        lg = self.m["logic"]
        xl, xr = W * 0.25, W * 0.75
        bw, bh = min(W * 0.38, 380), 78
        ys = [70, 200, 330]

        def short(s, n=110):
            s = " ".join((s or "").split())
            return s if len(s) <= n else s[: n - 1] + "…"

        def box(x, y, title, text, fill, edge):
            cv.create_rectangle(x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2,
                                fill=fill, outline=edge, width=2)
            cv.create_text(x, y - bh / 2 + 12, text=title, fill=edge,
                           font="PF.body_b")
            cv.create_text(x, y + 8, text=short(text) or "—",
                           width=bw - 16, fill=COL["text"],
                           font="PF.caption", justify="center")

        cv.create_text(xl, 18, text="Reality (forward)", fill=COL["red"],
                       font="PF.headline")
        cv.create_text(xr, 18, text="Proposal (backward)", fill=COL["ok"],
                       font="PF.headline")
        left = [("Cause", lg["cause"]), ("Effect", lg["effect"]),
                ("Reality = Problem", lg["reality"] or lg["problem"])]
        right = [("Trick", lg["trick"]), ("antiEffect", lg["antieffect"]),
                 ("Value = Expectation", lg["value"] or lg["expectation"])]
        for (t, s), y in zip(left, ys):
            box(xl, y, t, s, "#FFF1F0", COL["red"])
        for (t, s), y in zip(right, ys):
            box(xr, y, t, s, "#EAF9EE", COL["ok"])
        for x in (xl, xr):
            for y0, y1 in zip(ys[:-1], ys[1:]):
                cv.create_line(x, y0 + bh / 2 + 2, x, y1 - bh / 2 - 2,
                               arrow="last", width=2, fill=COL["tertiary"],
                               arrowshape=(9, 10, 4))
        labels = ["replaced by", "opposite", "opposite  →  Aha!"]
        for y, lab in zip(ys, labels):
            cv.create_line(xl + bw / 2, y, xr - bw / 2, y, arrow="both",
                           width=2, dash=(4, 3), fill=COL["accent"])
            cv.create_text(W / 2, y - 10, text=lab, fill=COL["accent"],
                           font="PF.caption_i")
        exp = lg["expectation"].strip()
        if exp and exp != lg["value"].strip():
            cv.create_text(W / 2, ys[-1] + bh / 2 + 24,
                           text="Expectation: " + short(exp, 140),
                           fill=COL["muted"], width=W - 40)

    def export_eps(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".eps", initialfile="logical_structure.eps",
            filetypes=[("Encapsulated PostScript", "*.eps")])
        if path:
            self.canvas.postscript(file=path, colormode="color")
            self.app.status(f"Diagram saved to {path}")

    def copy_text(self):
        lg = self.m["logic"]
        txt = (f"Cause: {lg['cause']}\n  → Effect: {lg['effect']}\n"
               f"  → Reality/Problem: {lg['reality']}\n"
               f"Trick: {lg['trick']}\n  → antiEffect: {lg['antieffect']}\n"
               f"  → Value: {lg['value']}\nExpectation: {lg['expectation']}\n")
        self.clipboard_clear()
        self.clipboard_append(txt)
        self.app.status("Logical structure copied to the clipboard.")


# ==========================================================================
# Title, topic sentence, most relevant conventional technology
# ==========================================================================
class TitlePage(Page):
    key = "title"

    def build(self):
        c = card(self.body, "Title of the paper")
        self.vt = WrapLabel(c, "", bg=COL["card"], fg=COL["muted"])
        self.vt.pack(fill="x", pady=(0, 6))
        conj = ComboField(c, "Conjunction", G.CONJUNCTIONS, readonly=False,
                          width=20)
        conj.pack(anchor="w", pady=4)
        self.bind_path(conj, "title.conjunction")
        self.F = TextField(c, "F.  Value + conjunction + Trick", height=2,
                           font="PF.text_l")
        self.F.pack(fill="x", pady=4)
        self.bind_path(self.F, "title.F", after=self.update_preview)
        button_row(c, [("Compose F from the 3 points", self.compose_f)],
                   pady=(0, 6))
        self.G = TextField(c, "G.  Variant using all or part of Value, Trick "
                           "and Problem (only if it beats F)", height=2,
                           font="PF.text_l")
        self.G.pack(fill="x", pady=4)
        self.bind_path(self.G, "title.G", after=self.update_preview)
        ch = RadioField(c, "Use:", [("F", "F"), ("G", "G")])
        ch.pack(anchor="w", pady=4)
        self.bind_path(ch, "title.chosen", after=self.update_preview)

        c = card(self.body, "Topic sentence of the abstract",
                 "'This paper proposes/presents' followed by the title. This "
                 "sentence opens the abstract and the last paragraph of the "
                 "introduction.")
        vb = ComboField(c, "Verb", ["proposes", "presents"], width=15)
        vb.pack(anchor="w", pady=4)
        self.bind_path(vb, "title.verb")
        self.topic = TextField(c, "Topic sentence", height=2)
        self.topic.pack(fill="x", pady=4)
        self.bind_path(self.topic, "title.topic_sentence")
        button_row(c, [("Compose from the chosen title", self.compose_topic)])

        c = card(self.body, "Most relevant conventional technology",
                 "The single prior work that has your Problem (C, D or E). It "
                 "becomes slide 2-3 and the second-to-last paragraph of the "
                 "introduction.")
        specs = [("first_author", "1st author"),
                 ("title_start", "Title starts with ..."),
                 ("venue", "Journal / conference"),
                 ("date", "Month / year"),
                 ("ref_key", "Citation key or number (optional)")]
        ws = grid_fields(c, [lambda p, l=l: LineField(p, l) for _, l in specs])
        for w, (k, _) in zip(ws, specs):
            self.bind_path(w, f"conventional.{k}")
        for k, label in (("value", "Its Value"), ("trick", "Its Trick"),
                         ("problem", "Its Problem (= your solved Problem)")):
            f = TextField(c, label, height=2)
            f.pack(fill="x", pady=3)
            self.bind_path(f, f"conventional.{k}")
            if k == "problem":
                self.conv_problem = f
        button_row(c, [("Fill from my .bib\u2026", self.fill_from_bib),
                       ("Copy my solved Problem here", self.copy_problem)])

    def on_refresh(self):
        tp = self.m["three_point"]
        dash = "—"
        self.vt.configure(text=f"Value: {tp['value'] or dash}     |     "
                               f"Trick: {tp['trick'] or dash}     |     "
                               f"Problem: {tp['problem'] or dash}")

    def update_preview(self):
        pass

    def compose_f(self):
        f = D.compose_title_f(self.m)
        if not f:
            messagebox.showinfo("PaperFlow", "Fill in Value and Trick in the "
                                "3-Point Analysis first.")
            return
        self.F.set(f)
        self.F._emit(f)

    def compose_topic(self):
        t = M.compose_topic_sentence(self.m)
        if not t:
            messagebox.showinfo("PaperFlow", "Write a title (F or G) first.")
            return
        self.topic.set(t)
        self.topic._emit(t)

    def fill_from_bib(self):
        from . import latex as L
        ents = L.bib_entries(self.m)
        if not ents:
            messagebox.showinfo("PaperFlow", "Attach your .bib first (Project "
                                "page, LaTeX & Overleaf card).")
            return
        e = choose_bib_entry(self.winfo_toplevel(), ents)
        if not e:
            return
        cv = self.m["conventional"]
        month = (e.get("month") or "").strip().capitalize()
        cv.update(first_author=L.first_author(e),
                  title_start=" ".join(e["title"].split()[:6]) + " ...",
                  venue=e["journal"], date=f"{month} {e['year']}".strip(),
                  ref_key=e["key"])
        self.app.changed()
        self.refresh()

    def copy_problem(self):
        pr = self.m["three_point"]["problem"]
        self.conv_problem.set(pr)
        self.conv_problem._emit(pr)


# ==========================================================================
# Slide first
# ==========================================================================
STATUS = ["to do", "draft", "done"]


class SlidesPage(Page):
    key = "slides"
    scroll = False

    def build(self):
        pane = ttk.PanedWindow(self.body, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=22, pady=(0, 16))
        left = tk.Frame(pane, bg=COL["bg"])
        right = tk.Frame(pane, bg=COL["bg"])
        pane.add(left, weight=3)
        pane.add(right, weight=4)
        self.fix_sash(pane, 0.5)

        fr, self.tree = make_tree(left, [("n", "#"), ("title", "Slide"),
                                         ("role", "Role"),
                                         ("status", "Status"),
                                         ("prep", "Prep."),
                                         ("section", "→ Section")],
                                  [34, 200, 170, 60, 44, 120], height=5,
                                  stretch_col="title")
        fr.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.tag_configure("done", foreground=COL["ok"])
        self.tree.tag_configure("draft", foreground=COL["warn"])
        button_row(left, [("Add", self.add), ("Duplicate", self.dup),
                          ("Delete", self.delete), ("↑", self.up),
                          ("↓", self.down)])
        button_row(left, [("Next to prepare →", self.next_prep, "primary"),
                          ("Pre-fill messages", self.prefill)])
        button_row(left, [("Reset to 10-slide plan", self.reset),
                          ("Export .pptx", self.export_pptx),
                          ("Export .md", self.export_md)])
        WrapLabel(left, "'Prep.' is the recommended order of preparation: "
                  "1 = conclusion first, then trick details, trick, problem, "
                  "most relevant work, evaluation, background last.",
                  bg=COL["bg"], fg=COL["muted"]).pack(fill="x", pady=(8, 0))

        sf = ScrollFrame(right)
        sf.pack(fill="both", expand=True)
        c = card(sf.inner, "Slide")
        self.binder = ItemBinder(self.app, on_change=self.item_changed)
        role_opts = [(k, v[0]) for k, v in M.SLIDE_ROLES.items()]
        b = self.binder
        b.bind(self._pk(ComboField(c, "Role", role_opts)), "role")
        b.bind(self._pk(LineField(c, "Slide title")), "title")
        b.bind(self._pk(TextField(c, "Key message (one sentence)",
                                  "Becomes the topic sentence of the "
                                  "paragraph that grows from this slide.",
                                  height=2, font="PF.text_l")), "message")
        b.bind(self._pk(TextField(c, "Content (bullets, one per line)",
                                  "Telegraphic style, as on a slide with "
                                  ">= 24 pt font. Each bullet becomes a "
                                  "supporting sentence.", height=9)), "content")
        b.bind(self._pk(LineField(c, "Figures / tables on this slide")),
               "figures")
        row = tk.Frame(c, bg=COL["card"])
        row.pack(fill="x")
        row.columnconfigure(0, weight=2, uniform="s")
        row.columnconfigure(1, weight=3, uniform="s")
        self.status_f = ComboField(row, "Status", STATUS, width=6)
        self.status_f.grid(row=0, column=0, sticky="new", padx=(0, 12))
        b.bind(self.status_f, "status")
        self.section_f = ComboField(row, "Grows into section", [], width=6)
        self.section_f.grid(row=0, column=1, sticky="new")
        b.bind(self.section_f, "section")
        self.binder.load(None)

    @staticmethod
    def _pk(w):
        w.pack(fill="x", pady=4)
        return w

    # ---------------------------------------------------------------------
    def slides(self):
        return self.m["slides"]

    def _row(self, i, s):
        role = M.SLIDE_ROLES.get(s["role"], M.SLIDE_ROLES["other"])
        sec = M.section(self.m, s.get("section", ""))
        return (i + 1, s["title"], role[0], s["status"], role[1],
                sec["heading"] if sec else "")

    def on_refresh(self, select=None):
        self.section_f.set_options([(s["key"], s["heading"])
                                    for s in self.m["sections"]])
        cur = select or (self.binder.item["id"] if self.binder.item else None)
        self.tree.delete(*self.tree.get_children())
        for i, s in enumerate(self.slides()):
            self.tree.insert("", "end", iid=s["id"], values=self._row(i, s),
                             tags=(s["status"].replace(" ", ""),))
        ids = [s["id"] for s in self.slides()]
        if cur in ids:
            self.tree.selection_set(cur)
            self.tree.see(cur)
        else:
            self.binder.load(None)

    def on_select(self, _e=None):
        sel = self.tree.selection()
        item = next((s for s in self.slides() if sel and s["id"] == sel[0]),
                    None)
        if item is not self.binder.item:
            self.binder.load(item)

    def item_changed(self, key):
        s = self.binder.item
        if key == "role":
            s["section"] = M.SLIDE_ROLES.get(s["role"],
                                             M.SLIDE_ROLES["other"])[2]
            self.section_f.set(s["section"])
        i = self.slides().index(s)
        self.tree.item(s["id"], values=self._row(i, s),
                       tags=(s["status"].replace(" ", ""),))

    def _sel_index(self):
        s = self.binder.item
        return self.slides().index(s) if s in self.slides() else None

    def add(self):
        i = self._sel_index()
        s = M.new_slide("other", "New slide")
        self.slides().insert(len(self.slides()) if i is None else i + 1, s)
        self.app.changed()
        self.on_refresh(select=s["id"])

    def dup(self):
        i = self._sel_index()
        if i is None:
            return
        import copy
        s = copy.deepcopy(self.slides()[i])
        s["id"] = M.new_id()
        s["title"] += " (copy)"
        self.slides().insert(i + 1, s)
        self.app.changed()
        self.on_refresh(select=s["id"])

    def delete(self):
        i = self._sel_index()
        if i is None or not messagebox.askyesno("Delete", "Delete this slide?"):
            return
        del self.slides()[i]
        self.binder.load(None)
        self.app.changed()
        self.on_refresh()

    def _move(self, d):
        i = self._sel_index()
        sl = self.slides()
        if i is None or not 0 <= i + d < len(sl):
            return
        sl[i], sl[i + d] = sl[i + d], sl[i]
        self.app.changed()
        self.on_refresh(select=sl[i + d]["id"])

    def up(self):
        self._move(-1)

    def down(self):
        self._move(1)

    def next_prep(self):
        order = sorted(enumerate(self.slides()), key=lambda t: (
            M.SLIDE_ROLES.get(t[1]["role"], M.SLIDE_ROLES["other"])[1], t[0]))
        for _, s in order:
            if s["status"] != "done":
                self.tree.selection_set(s["id"])
                self.tree.see(s["id"])
                return
        messagebox.showinfo("PaperFlow", "All slides are marked done. Time to "
                            "grow them into the paper (stage 7).")

    def reset(self):
        if not messagebox.askyesno("Reset", "Replace all slides with the "
                                   "default 10-slide plan?"):
            return
        self.m["slides"] = [M.new_slide(r, t) for r, t in M.DEFAULT_SLIDE_PLAN]
        self.binder.load(None)
        self.app.changed()
        self.on_refresh()

    def prefill(self):
        m = self.m
        tp, ab, conv = m["three_point"], m["abstract"], m["conventional"]
        first_eval = True
        n = 0
        for s in self.slides():
            msg = ""
            r = s["role"]
            if r == "conclusion" and tp["value"]:
                msg = M.sentence("This work achieves " + M.lower_first(tp["value"]))
            elif r == "trick":
                msg = ab["trick_effect"] or (tp["trick"] and M.sentence(
                    "Proposed: " + M.lower_first(tp["trick"])))
            elif r == "problem":
                pr = conv["problem"] or tp["problem"]
                msg = pr and M.sentence("Problem: " + M.lower_first(pr))
            elif r == "most_relevant":
                msg = D.draft_most_relevant(m).split(". However")[0]
                msg = msg and M.sentence(msg)
            elif r == "evaluation" and first_eval and ab["evaluation"]:
                msg, first_eval = ab["evaluation"], False
            elif r == "background" and m["intro"]["applications"]:
                msg = M.sentence(m["intro"]["applications"].split(".")[0])
            if msg and not s["message"].strip():
                s["message"] = msg
                n += 1
        self.app.changed()
        self.on_refresh()
        self.on_select()
        if self.binder.item:
            self.binder.load(self.binder.item)
        self.app.status(f"Pre-filled {n} slide message(s) from the logic design.")

    def export_pptx(self):
        try:
            import pptx  # noqa: F401
        except ImportError:
            messagebox.showerror("PaperFlow", "PowerPoint export needs the "
                                 "python-pptx package:\n\n  pip install "
                                 "python-pptx")
            return
        path = self.app.ask_save(".pptx", "PowerPoint", "_slides")
        if path:
            from .export import slides_pptx
            slides_pptx(self.m, path)
            self.app.status(f"Slides exported to {path}")

    def export_md(self):
        path = self.app.ask_save(".md", "Markdown", "_slides")
        if path:
            from .export import slides_markdown
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(slides_markdown(self.m))
            self.app.status(f"Slide outline exported to {path}")


def choose_bib_entry(parent, entries):
    """Small searchable chooser for one BibTeX entry."""
    from . import latex as L
    top = tk.Toplevel(parent)
    top.title("Choose a reference")
    top.configure(bg=COL["bg"])
    top.geometry("620x480")
    top.transient(parent)
    tk.Label(top, text="Choose the most relevant conventional work",
             bg=COL["bg"], font="PF.title3").pack(fill="x", padx=18,
                                                   pady=(16, 6))
    search = LineField(top, placeholder="Search author, title, year\u2026")
    search.pack(fill="x", padx=18)
    box, lb = make_list(top, height=12)
    box.pack(fill="both", expand=True, padx=18, pady=8)
    shown = []

    def fill(*_):
        q = search.get().strip().lower()
        shown[:] = [e for e in entries if not q or q in
                    " ".join([e["key"], e["author"], e["title"],
                              e["year"]]).lower()]
        lb.delete(0, "end")
        for e in shown:
            lb.insert("end", f"{L.first_author(e)} ({e['year']}): {e['title']}")
    search.on_change = fill
    fill()
    res = {"e": None}

    def ok(_e=None):
        sel = lb.curselection()
        if sel:
            res["e"] = shown[sel[0]]
        top.destroy()
    lb.bind("<Double-Button-1>", ok)
    row = tk.Frame(top, bg=COL["bg"])
    row.pack(fill="x", padx=18, pady=(0, 14))
    button(row, "Use this reference", ok, "primary").pack(side="right")
    button(row, "Cancel", top.destroy).pack(side="right", padx=8)
    top.grab_set()
    parent.wait_window(top)
    return res["e"]
