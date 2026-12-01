"""Stage pages, part B: abstract, introduction, manuscript, figures,
terminology, review, submission."""
from __future__ import annotations

import os
import re
import tkinter as tk
from tkinter import filedialog, simpledialog, ttk

from . import checks as C
from . import dialogs as messagebox
from . import drafting as D
from . import export as X
from . import guide as G
from . import model as M
from .pages_a import ItemBinder, Page, grid_fields
from .widgets import (COL, LEVEL_COLOR, Rounded, draw_ring, make_list, round_rect, CheckField, ComboField, LineField,
                      RadioField, ScrollFrame, TextField, WrapLabel, button,
                      button_row, card, make_tree)


def _set_emit(field, value):
    field.set(value)
    field._emit(value)


# ==========================================================================
# Abstract
# ==========================================================================
class AbstractPage(Page):
    key = "abstract"

    def build(self):
        c = card(self.body, "1. Topic sentence  (already completed)",
                 "'This paper proposes/presents' + the title.")
        self.topic = TextField(c, height=2)
        self.topic.pack(fill="x")
        self.bind_path(self.topic, "abstract.topic", after=self.update_preview)
        button_row(c, [("Use the topic sentence from stage 3", self.pull_topic)])

        c = card(self.body, "2. Trick + verb + Effect  (one sentence, active voice)",
                 "The Effect is the other side of the Problem, and it brings "
                 "the Value. Example from the lecture's crystal-growth case: "
                 "'Reactant-gas delivery by a tube prevents gas diffusion.'")
        ws = grid_fields(c, [lambda p: LineField(p, "Trick (subject)"),
                             lambda p: ComboField(p, "Verb", G.ABSTRACT_VERBS,
                                                  readonly=False),
                             lambda p: LineField(p, "Effect (object)")], cols=3)
        for w, k in zip(ws, ("ae_trick", "ae_verb", "ae_effect")):
            self.bind_path(w, f"abstract.{k}")
        self.te = TextField(c, "Sentence", height=2)
        self.te.pack(fill="x", pady=4)
        self.bind_path(self.te, "abstract.trick_effect", after=self.update_preview)
        button_row(c, [("Pre-fill Trick/Effect from logic design", self.prefill_te),
                       ("Compose sentence", self.compose_te, "primary")])

        c = card(self.body, "3. Trick details and rationale  (max. 2 sentences)",
                 "Name the components/operations of the Trick and say why each "
                 "works (its partial effect) and how they combine into the "
                 "final effect.")
        self.det = TextField(c, height=4, counter="sentences", limit=2)
        self.det.pack(fill="x")
        self.bind_path(self.det, "abstract.trick_details",
                       after=self.update_preview)

        c = card(self.body, "4. Evaluation  (one sentence)",
                 "Essential conditions + numbers from the results + comparison "
                 "with the conventional technology (with numbers).")
        ws = grid_fields(c, [lambda p: LineField(p, "Essential conditions",
                                                 "e.g. 'On a 2-in. sapphire "
                                                 "substrate'"),
                             lambda p: LineField(p, "Results with numbers"),
                             lambda p: LineField(p, "Comparison with conventional",
                                                 "e.g. 'the highest reported "
                                                 "for ...' / '3x lower than ...'")],
                         cols=3)
        for w, k in zip(ws, ("ev_conditions", "ev_results", "ev_comparison")):
            self.bind_path(w, f"abstract.{k}")
        self.ev = TextField(c, "Sentence", height=3)
        self.ev.pack(fill="x", pady=4)
        self.bind_path(self.ev, "abstract.evaluation", after=self.update_preview)
        button_row(c, [("Compose sentence", self.compose_ev, "primary")])
        self.ev_check = tk.Label(c, text="", bg=COL["card"], anchor="w",
                                 justify="left")
        self.ev_check.pack(fill="x", pady=(6, 0))

        c = card(self.body, "Assembled abstract")
        self.wc = tk.Label(c, text="", bg=COL["card"], anchor="w",
                           font="PF.body_b")
        self.wc.pack(fill="x")
        self.preview = TextField(c, height=8, readonly=True)
        self.preview.pack(fill="x", pady=4)
        button_row(c, [("Copy to clipboard", self.copy),
                       ("Send to manuscript (Abstract section)", self.send)])

    def on_refresh(self):
        self.update_preview()

    def pull_topic(self):
        t = self.m["title"]["topic_sentence"] or M.compose_topic_sentence(self.m)
        if not t:
            messagebox.showinfo("PaperFlow", "Write the title and topic "
                                "sentence in stage 3 first.")
            return
        _set_emit(self.topic, t)

    def prefill_te(self):
        a, lg, tp = self.m["abstract"], self.m["logic"], self.m["three_point"]
        if not a["ae_trick"]:
            a["ae_trick"] = lg["trick"] or tp["trick"]
        if not a["ae_effect"]:
            a["ae_effect"] = lg["antieffect"]
        self.app.changed()
        self.refresh()

    def compose_te(self):
        s = D.compose_trick_effect(self.m)
        if s:
            _set_emit(self.te, s)

    def compose_ev(self):
        s = D.compose_evaluation(self.m)
        if s:
            _set_emit(self.ev, s)

    def update_preview(self):
        txt = M.assembled_abstract(self.m)
        self.preview.set(txt)
        lim = C._int(self.m["meta"]["abstract_word_limit"])
        n = C.word_count(txt)
        self.wc.configure(text=f"{n} words" + (f" / limit {lim}" if lim else ""),
                          fg=COL["fail"] if lim and n > lim else COL["text"])
        ev = self.m["abstract"]["evaluation"]
        if ev.strip():
            msgs = []
            msgs.append(("ok", "contains numbers") if C.has_number(ev)
                        else ("warn", "no numbers"))
            msgs.append(("ok", "compares with conventional")
                        if any(k in ev.lower() for k in C.COMPARISON_MARKERS)
                        else ("warn", "no comparison with conventional work"))
            nsent = C.sentence_count(ev)
            msgs.append(("ok", "one sentence") if nsent <= 1
                        else ("warn", f"{nsent} sentences"))
            worst = "warn" if any(l == "warn" for l, _ in msgs) else "ok"
            self.ev_check.configure(
                text="   ".join(f"{C.LEVEL_ICON[l]} {t}" for l, t in msgs),
                fg=LEVEL_COLOR[worst])
        else:
            self.ev_check.configure(text="")

    def copy(self):
        self.clipboard_clear()
        self.clipboard_append(M.assembled_abstract(self.m))
        self.app.status("Abstract copied.")

    def send(self):
        s = M.section(self.m, "abstract")
        if s is None:
            return
        new = M.assembled_abstract(self.m)
        if s["text"].strip() and s["text"].strip() != new and not \
                messagebox.askyesno("Overwrite?", "The manuscript's Abstract "
                                    "section has different text. Replace it?"):
            return
        s["text"] = new
        self.app.changed()
        self.app.status("Abstract copied into the manuscript.")


# ==========================================================================
# Introduction (designed backwards)
# ==========================================================================
class IntroPage(Page):
    key = "intro"

    def build(self):
        c = card(self.body, "Step 1 - Second-to-last paragraph: the most "
                 "relevant conventional work",
                 "Its Value, its Trick, and its Problem (= the Problem you "
                 "solve). Reviewers look here to find the problem.")
        self.conv = WrapLabel(c, "", bg=COL["card"], fg=COL["muted"])
        self.conv.pack(fill="x")
        self.mr = TextField(c, height=5)
        self.mr.pack(fill="x", pady=4)
        self.bind_path(self.mr, "intro.most_relevant")
        button_row(c, [("Draft from stage 3 (conventional technology)",
                        self.draft_mr)])

        c = card(self.body, "Step 2 - Trace the research history backwards",
                 "One paragraph per earlier line of work, each with its Value, "
                 "Trick and Problem; each Problem motivates the next work. "
                 "Writing backwards, add earlier work at the TOP; the list "
                 "shows the order in the paper (oldest first).")
        fr, self.tree = make_tree(c, [("ref", "Ref."), ("value", "Value"),
                                      ("problem", "Problem")],
                                  [100, 300, 300], height=5, stretch_col="value")
        fr.pack(fill="x")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        button_row(c, [("Add earlier work (at top)", self.add),
                       ("Delete", self.delete), ("↑", lambda: self.move(-1)),
                       ("↓", lambda: self.move(1))])
        self.binder = ItemBinder(self.app, on_change=self.item_changed)
        ws = grid_fields(c, [lambda p: LineField(p, "Reference"),
                             lambda p: LineField(p, "Value"),
                             lambda p: LineField(p, "Trick"),
                             lambda p: LineField(p, "Problem")], cols=4)
        for w, k in zip(ws, ("ref", "value", "trick", "problem")):
            self.binder.bind(w, k)
        self.hist_text = TextField(c, "Paragraph", height=4)
        self.hist_text.pack(fill="x", pady=4)
        self.binder.bind(self.hist_text, "text")
        button_row(c, [("Draft paragraph from V/T/P", self.draft_hist)])
        self.binder.load(None)

        c = card(self.body, "Step 3 - Paragraph 1: why it matters",
                 "General applications and how this field benefits daily "
                 "life. Do NOT open with the problem or a research history.")
        f = TextField(c, height=4)
        f.pack(fill="x")
        self.bind_path(f, "intro.applications")

        c = card(self.body, "Step 4 - Last paragraph",
                 "Topic sentence (copied from the abstract) + what each "
                 "section does. Patterns: 'Section 2 describes ...', 'The "
                 "proposed ... is presented in Section 3.'")
        self.last = TextField(c, height=5)
        self.last.pack(fill="x")
        self.bind_path(self.last, "intro.last_paragraph")
        button_row(c, [("Draft (topic sentence + Trick/Effect + roadmap)",
                        self.draft_last)])

        c = card(self.body, "Assemble")
        self.info = tk.Label(c, text="", bg=COL["card"], anchor="w")
        self.info.pack(fill="x")
        button_row(c, [("Assemble into the manuscript's Introduction",
                        self.assemble, "primary")])

    def hist(self):
        return self.m["intro"]["history"]

    def on_refresh(self, select=None):
        cv = self.m["conventional"]
        self.conv.configure(text=f"{cv['first_author'] or '?'} - "
                                 f"Value: {cv['value'] or '?'} | Trick: "
                                 f"{cv['trick'] or '?'} | Problem: "
                                 f"{cv['problem'] or self.m['three_point']['problem'] or '?'}")
        cur = select if select is not None else (
            self.hist().index(self.binder.item)
            if self.binder.item in self.hist() else None)
        self.tree.delete(*self.tree.get_children())
        for i, h in enumerate(self.hist()):
            self.tree.insert("", "end", iid=str(i),
                             values=(h["ref"], h["value"], h["problem"]))
        if cur is not None and cur < len(self.hist()):
            self.tree.selection_set(str(cur))
        else:
            self.binder.load(None)
        n = C.word_count(D.assemble_introduction(self.m))
        self.info.configure(text=f"Assembled introduction: {n} words, "
                                 f"{2 + len(self.hist()) + 1} paragraphs planned.")

    def on_select(self, _e=None):
        sel = self.tree.selection()
        item = self.hist()[int(sel[0])] if sel else None
        if item is not self.binder.item:
            self.binder.load(item)

    def item_changed(self, key):
        h = self.binder.item
        i = self.hist().index(h)
        self.tree.item(str(i), values=(h["ref"], h["value"], h["problem"]))

    def add(self):
        self.hist().insert(0, {"ref": "", "value": "", "trick": "",
                               "problem": "", "text": ""})
        self.app.changed()
        self.binder.item = None
        self.on_refresh(select=0)

    def delete(self):
        if self.binder.item in self.hist():
            self.hist().remove(self.binder.item)
            self.binder.load(None)
            self.app.changed()
            self.on_refresh()

    def move(self, d):
        h = self.hist()
        if self.binder.item not in h:
            return
        i = h.index(self.binder.item)
        if 0 <= i + d < len(h):
            h[i], h[i + d] = h[i + d], h[i]
            self.app.changed()
            self.on_refresh(select=i + d)

    def draft_mr(self):
        t = D.draft_most_relevant(self.m)
        if t:
            _set_emit(self.mr, t)

    def draft_hist(self):
        if self.binder.item is not None:
            _set_emit(self.hist_text, D.draft_history_paragraph(self.binder.item, self.m))

    def draft_last(self):
        t = D.draft_last_paragraph(self.m)
        if t:
            _set_emit(self.last, t)

    def assemble(self):
        s = M.section(self.m, "introduction")
        if s is None:
            messagebox.showerror("PaperFlow", "No 'introduction' section exists.")
            return
        new = D.assemble_introduction(self.m)
        if s["text"].strip() and s["text"].strip() != new and not \
                messagebox.askyesno("Overwrite?", "The manuscript's "
                                    "Introduction has different text (maybe "
                                    "edited there). Replace it?"):
            return
        s["text"] = new
        self.app.changed()
        self.app.status("Introduction assembled into the manuscript.")


# ==========================================================================
# Manuscript: grow slides into sections
# ==========================================================================
class ManuscriptPage(Page):
    key = "manuscript"
    scroll = False

    def build(self):
        pane = ttk.PanedWindow(self.body, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=22, pady=(0, 16))
        left = tk.Frame(pane, bg=COL["bg"])
        mid = tk.Frame(pane, bg=COL["bg"])
        right = tk.Frame(pane, bg=COL["bg"])
        pane.add(left, weight=2)
        pane.add(mid, weight=6)
        pane.add(right, weight=3)
        self.fix_sash(pane, 0.19, 0.66)

        fr, self.tree = make_tree(left, [("h", "Section"), ("w", "Words")],
                                  [115, 58], height=12, stretch_col="h")
        fr.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        button_row(left, [("Add", self.add), ("Delete", self.delete)])
        button_row(left, [("↑", lambda: self.move(-1)),
                          ("↓", lambda: self.move(1))])
        self.total = tk.Label(left, text="", bg=COL["bg"], anchor="w",
                              font="PF.body_b")
        self.total.pack(fill="x", pady=(8, 0))

        self.binder = ItemBinder(self.app, on_change=self.item_changed)
        top = tk.Frame(mid, bg=COL["bg"])
        top.pack(fill="x")
        self.heading = LineField(top, "Section heading")
        self.heading.pack(side="left", fill="x", expand=True)
        self.binder.bind(self.heading, "heading")
        self.view = RadioField(top, "", [("write", "Write"), ("split", "Split"),
                                         ("preview", "Preview")])
        self.view.pack(side="right", anchor="s", padx=(12, 0))
        self.view.on_change = self._set_view
        self.work = tk.Frame(mid, bg=COL["bg"])
        self.work.pack(fill="both", expand=True, pady=(6, 0))
        self.work.rowconfigure(0, weight=1)
        self.editor = TextField(self.work, "", height=20, counter="words",
                                font="PF.text_l", stretch=True)
        self.binder.bind(self.editor, "text")
        from .preview import Preview
        self.preview = Preview(self.work)
        self.view.set("write")
        self._set_view("write")

        self.tab = RadioField(right, "", [("slides", "Slides"),
                                          ("figures", "Figures"),
                                          ("refs", "References")])
        self.tab.pack(anchor="w", pady=(0, 8))
        self.tab.on_change = self._show_tab
        self.tabs = {k: tk.Frame(right, bg=COL["bg"])
                     for k in ("slides", "figures", "refs")}

        t = self.tabs["slides"]
        tk.Label(t, text="Slides that grow into this section",
                 bg=COL["bg"], font="PF.body_b", anchor="w").pack(fill="x")
        box, self.slide_list = make_list(t, height=6)
        box.pack(fill="x", pady=(4, 0))
        self.slide_list.bind("<<ListboxSelect>>", self.show_slide)
        self.slide_view = TextField(t, height=8, readonly=True, stretch=True)
        self.slide_view.pack(fill="both", expand=True, pady=4)
        button_row(t, [("Insert scaffold at cursor", self.insert_scaffold,
                        "primary")])
        self.reimport_row = button_row(t, [
            ("Re-import from stage 5/6", self.reimport)])

        t = self.tabs["figures"]
        tk.Label(t, text="Figures", bg=COL["bg"], font="PF.body_b",
                 anchor="w").pack(fill="x")
        box, self.fig_list = make_list(t, height=8)
        box.pack(fill="both", expand=True, pady=(4, 0))
        button_row(t, [("Place figure here", self.insert_figure, "primary")])
        button_row(t, [("Insert reference", self.insert_figref),
                       ("Insert description", self.insert_figdesc)])
        WrapLabel(t, "In LaTeX mode, 'Place figure here' puts the figure "
                  "block at the cursor; figures you don't place go to the "
                  "end of the document.", bg=COL["bg"], fg=COL["muted"],
                  font="PF.caption").pack(fill="x", pady=(6, 0))

        t = self.tabs["refs"]
        self.ref_search = LineField(t, placeholder="Search author, title, year\u2026")
        self.ref_search.pack(fill="x")
        self.ref_search.on_change = lambda v: self._fill_refs()
        box, self.ref_list = make_list(t, height=10)
        self.ref_list.configure(selectmode="extended")
        box.pack(fill="both", expand=True, pady=(6, 0))
        self.ref_list.bind("<Double-Button-1>", lambda e: self.insert_cite())
        self.ref_info = WrapLabel(t, "", bg=COL["bg"], fg=COL["muted"],
                                  font="PF.caption")
        self.ref_info.pack(fill="x", pady=(4, 0))
        button_row(t, [("Insert \\cite{}", self.insert_cite, "primary")])
        self._refs = []
        self.tab.set("slides")
        self._show_tab("slides")
        self._hl_job = None
        self.editor.text.bind("<<Modified>>", lambda e: self._schedule_hl(),
                              add="+")
        self.binder.load(None)
        self._slides = []

    def secs(self):
        return self.m["sections"]

    # ---------------------------------------------------------- views
    def _set_view(self, mode):
        self._mode = mode
        self.editor.grid_forget()
        self.preview.grid_forget()
        for c in (0, 1):
            self.work.columnconfigure(c, weight=0, uniform="")
        if mode in ("write", "split"):
            self.editor.grid(row=0, column=0, sticky="nsew",
                             padx=(0, 8 if mode == "split" else 0))
            self.work.columnconfigure(0, weight=1, uniform="v")
        if mode in ("split", "preview"):
            col = 1 if mode == "split" else 0
            self.preview.grid(row=0, column=col, sticky="nsew")
            self.work.columnconfigure(col, weight=1, uniform="v")
            self.preview.schedule(self.m, 30)
            self.after(120, self._see_current)

    def _see_current(self):
        if self.binder.item:
            self.preview.see_section(self.binder.item["key"])

    def _live_preview(self):
        if getattr(self, "_mode", "write") != "write":
            self.preview.schedule(self.m)

    # ---------------------------------------------------------- tabs, refs
    def _show_tab(self, key):
        for k, f in self.tabs.items():
            f.pack_forget()
        self.tabs[key].pack(fill="both", expand=True)

    def _fill_refs(self):
        from . import latex as L
        q = self.ref_search.get().strip().lower()
        ents = L.bib_entries(self.m)
        self._refs = [e for e in ents if not q or q in
                      " ".join([e["key"], e["author"], e["title"], e["year"],
                                e["journal"]]).lower()]
        self.ref_list.delete(0, "end")
        for e in self._refs:
            who = L.first_author(e).split(" ")[-1] if e["author"] else e["key"]
            self.ref_list.insert("end", f"{who} {e['year']}: {e['title'][:70]}")
        if not ents:
            self.ref_info.configure(text="No bibliography yet: attach your "
                                    ".bib on the Project page (LaTeX card).")
        elif not L.is_latex(self.m):
            self.ref_info.configure(text="Switch the paper to LaTeX on the "
                                    "Project page to insert \\cite{} commands.")
        else:
            self.ref_info.configure(text=f"{len(ents)} references. Select one "
                                    "or more (Cmd/Ctrl-click) and insert.")

    def insert_cite(self):
        from . import latex as L
        sel = self.ref_list.curselection()
        if not sel or self.binder.item is None:
            return
        if not L.is_latex(self.m):
            if not messagebox.askyesno(
                    "LaTeX", "Citations need the LaTeX mode. Switch this paper "
                    "to LaTeX now?"):
                return
            self.m["meta"]["latex_mode"] = True
            self.app.changed()
            self._fill_refs()
        keys = ",".join(self._refs[i]["key"] for i in sel)
        self.editor.text.insert("insert", f"~\\cite{{{keys}}}")
        self.editor.text.focus_set()

    # ---------------------------------------------------------- highlighting
    def _schedule_hl(self):
        if self._hl_job:
            self.after_cancel(self._hl_job)
        self._hl_job = self.after(250, self._highlight)

    def _highlight(self):
        import re as _re
        self._hl_job = None
        t = self.editor.text
        for tag in ("cmd", "math", "comment", "cite"):
            t.tag_remove(tag, "1.0", "end")
        if not self.m["meta"].get("latex_mode"):
            return
        t.tag_configure("cmd", foreground=COL["accent"])
        t.tag_configure("cite", foreground=COL["ok"])
        t.tag_configure("math", foreground=COL["purple"])
        t.tag_configure("comment", foreground=COL["tertiary"])
        text = t.get("1.0", "end-1c")
        for pat, tag in ((r"\\[a-zA-Z]+\*?", "cmd"),
                         (r"\\(cite[pt]?|ref|eqref)\{[^}]*\}", "cite"),
                         (r"(?<!\\)\$[^$]*(?<!\\)\$", "math"),
                         (r"(?<!\\)%.*", "comment")):
            for mm in _re.finditer(pat, text):
                t.tag_add(tag, f"1.0+{mm.start()}c", f"1.0+{mm.end()}c")

    def on_refresh(self, select=None):
        cur = select if select is not None else (
            self.binder.item["key"] if self.binder.item in self.secs() else None)
        self.tree.delete(*self.tree.get_children())
        for s in self.secs():
            self.tree.insert("", "end", iid=s["key"],
                             values=(s["heading"], C.word_count(s["text"])))
        self.fig_list.delete(0, "end")
        for i, f in enumerate(self.m["figures"], 1):
            self.fig_list.insert("end", f"Fig. {i}: {f['title']}")
        self._fill_refs()
        keys = [s["key"] for s in self.secs()]
        if cur not in keys and keys:
            cur = keys[0]
        if cur:
            self.tree.selection_set(cur)
            self.on_select()
        self.update_total()

    def update_total(self):
        n = sum(C.word_count(s["text"]) for s in self.secs()
                if s["key"] != "abstract")
        lim = C._int(self.m["meta"]["word_limit"])
        self.total.configure(text=f"Body: {n} words" + (f" / {lim}" if lim else ""),
                             fg=COL["fail"] if lim and n > lim else COL["text"])

    def on_select(self, _e=None):
        sel = self.tree.selection()
        item = next((s for s in self.secs() if sel and s["key"] == sel[0]), None)
        if item is not self.binder.item:
            self.binder.load(item)
            self._schedule_hl()
            if getattr(self, "_mode", "write") != "write":
                self.after(80, self._see_current)
        self.slide_list.delete(0, "end")
        self._slides = [s for s in self.m["slides"]
                        if item and s.get("section") == item["key"]]
        for s in self._slides:
            mark = "✔ " if s["status"] == "done" else "  "
            self.slide_list.insert("end", f"{mark}{s['title']}")
        self.slide_view.set("")
        if self._slides:
            self.slide_list.selection_set(0)
            self.show_slide()
        is_auto = item and item["key"] in ("abstract", "introduction")
        for w in self.reimport_row.winfo_children():
            w.configure(state="normal" if is_auto else "disabled")

    def item_changed(self, key):
        s = self.binder.item
        self.tree.item(s["key"], values=(s["heading"], C.word_count(s["text"])))
        self.update_total()
        self._live_preview()

    def show_slide(self, _e=None):
        sel = self.slide_list.curselection()
        if not sel:
            return
        s = self._slides[sel[0]]
        self.slide_view.set(f"MESSAGE: {s['message']}\n\n{s['content']}"
                            + (f"\n\nFIGURES: {s['figures']}" if s["figures"] else ""))

    def insert_scaffold(self):
        if self.binder.item is None:
            return
        sel = self.slide_list.curselection()
        slides = [self._slides[sel[0]]] if sel else self._slides
        if not slides:
            messagebox.showinfo("PaperFlow", "No slide is mapped to this "
                                "section (set 'Grows into section' in stage 4).")
            return
        chunks = []
        for s in slides:
            lines = [M.sentence(s["message"])] if s["message"].strip() else []
            for b in s["content"].splitlines():
                b = b.strip().lstrip("-*• ").strip()
                if b:
                    lines.append(f"[{b}]")
            chunks.append(" ".join(lines))
        self.editor.text.insert("insert", "\n\n".join(chunks) + "\n\n")

    def reimport(self):
        s = self.binder.item
        if not s:
            return
        new = (M.assembled_abstract(self.m) if s["key"] == "abstract"
               else D.assemble_introduction(self.m))
        if s["text"].strip() and not messagebox.askyesno(
                "Re-import", "Replace this section's text with the version "
                "built in the dedicated stage?"):
            return
        _set_emit(self.editor, new)

    def _latex_on(self):
        return bool(self.m["meta"].get("latex_mode"))

    def insert_figref(self):
        sel = self.fig_list.curselection()
        if sel:
            n = sel[0] + 1
            self.editor.text.insert("insert", f"Fig.~\\ref{{fig:{n}}}"
                                    if self._latex_on() else f"Fig. {n}")

    def insert_figdesc(self):
        sel = self.fig_list.curselection()
        if sel:
            f = self.m["figures"][sel[0]]
            txt = f["description"] or D.draft_figure_description(self.m, sel[0])
            if self._latex_on():
                from .latex import fig_refs
                txt = fig_refs(txt)
            self.editor.text.insert("insert", txt + " ")

    def insert_figure(self):
        """Place the figure itself (LaTeX figure block) at the cursor."""
        from . import latex as L
        sel = self.fig_list.curselection()
        if not sel or self.binder.item is None:
            return
        if not self._latex_on():
            if not messagebox.askyesno(
                    "LaTeX", "Placing a figure in the text needs the LaTeX "
                    "mode. Switch this paper to LaTeX now?"):
                return
            self.m["meta"]["latex_mode"] = True
            self.app.changed()
        n = sel[0] + 1
        if n in L.placed_figures(self.m):
            if not messagebox.askyesno(
                    "Figure already placed", f"Fig. {n} is already in the "
                    "text. Insert it again here?"):
                return
        self.editor.text.insert("insert", L.figure_env(self.m, n))
        self.editor.text.focus_set()

    def add(self):
        name = simpledialog.askstring("New section", "Heading:", parent=self)
        if not name:
            return
        key = re.sub(r"\W+", "_", name.lower()).strip("_") or "section"
        base, n = key, 2
        while M.section(self.m, key):
            key, n = f"{base}_{n}", n + 1
        i = self.secs().index(self.binder.item) + 1 if self.binder.item in \
            self.secs() else len(self.secs())
        self.secs().insert(i, {"key": key, "heading": name, "text": ""})
        self.app.changed()
        self.on_refresh(select=key)

    def delete(self):
        s = self.binder.item
        if not s:
            return
        if s["key"] in ("abstract", "introduction"):
            messagebox.showinfo("PaperFlow", "Abstract and Introduction are "
                                "linked to stages 5 and 6 and cannot be deleted.")
            return
        if not messagebox.askyesno("Delete", f"Delete section "
                                   f"'{s['heading']}' and its text?"):
            return
        self.secs().remove(s)
        self.binder.load(None)
        self.app.changed()
        self.on_refresh()

    def move(self, d):
        s = self.binder.item
        L = self.secs()
        if s not in L:
            return
        i = L.index(s)
        if 1 <= i + d < len(L) and i > 0:  # abstract stays first
            L[i], L[i + d] = L[i + d], L[i]
            self.app.changed()
            self.on_refresh(select=s["key"])


# ==========================================================================
# Figures
# ==========================================================================
class FiguresPage(Page):
    key = "figures"
    scroll = False

    def build(self):
        pane = ttk.PanedWindow(self.body, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=22, pady=(0, 16))
        left = tk.Frame(pane, bg=COL["bg"])
        right = tk.Frame(pane, bg=COL["bg"])
        pane.add(left, weight=2)
        pane.add(right, weight=5)
        self.fix_sash(pane, 0.3)
        fr, self.tree = make_tree(left, [("n", "#"), ("t", "Figure"),
                                         ("c", "Checks")], [40, 200, 60],
                                  height=12, stretch_col="t")
        fr.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        button_row(left, [("Add", self.add), ("Delete", self.delete),
                          ("↑", lambda: self.move(-1)),
                          ("↓", lambda: self.move(1))])
        button_row(left, [("Export Matplotlib style...", self.export_style)])
        WrapLabel(left, "Position: figures at the top of a column read best; "
                  "keep each figure close to the text that describes it and "
                  "drop any figure the story does not need.",
                  bg=COL["bg"], fg=COL["muted"]).pack(fill="x", pady=(8, 0))

        sf = ScrollFrame(right)
        sf.pack(fill="both", expand=True)
        b = self.binder = ItemBinder(self.app, on_change=self.item_changed)
        c = card(sf.inner, "Figure")
        b.bind(self._pk(LineField(c, "Title / caption")), "title")
        self.slide_f = ComboField(c, "Shown on slide", [])
        b.bind(self._pk(self.slide_f), "slide_id")

        c = card(sf.inner, "Table or graph?")
        self.purpose = ComboField(c, "What is the data for?", G.FIG_PURPOSES)
        b.bind(self._pk(self.purpose), "purpose")
        self.rec1 = tk.Label(c, text="", bg=COL["card"], anchor="w",
                             font="PF.body_b")
        self.rec1.pack(fill="x")
        self.nature = ComboField(c, "Nature of the data", G.FIG_NATURE)
        b.bind(self._pk(self.nature), "data_nature")
        self.rec2 = tk.Label(c, text="", bg=COL["card"], anchor="w",
                             font="PF.body_b")
        self.rec2.pack(fill="x")
        self.chart = LineField(c, "Chart type you will use")
        b.bind(self._pk(self.chart), "chart_type")
        button_row(c, [("Use recommendation", self.use_rec)])

        c = card(sf.inner, "Message and description",
                 "Decide the message first, then design the chart for it "
                 "(merge insensitive cases, show mean + range, align axes...). "
                 "If the message is clear at a glance: state it, then add "
                 "comments on exceptions. If not: stack clear partial "
                 "observations, general before exceptions, then the final "
                 "message.")
        self.msg = TextField(c, "Message of the figure (one sentence)", height=2)
        b.bind(self._pk(self.msg), "message")
        b.bind(self._pk(RadioField(c, "Message clear at a glance?",
                                   [("yes", "Yes"), ("no", "No")])),
               "clear_at_glance")
        b.bind(self._pk(TextField(c, "Additional comments / exceptions /"
                                  " partial observations", height=2)), "extra")
        self.desc = TextField(c, "In-text description", height=4)
        b.bind(self._pk(self.desc), "description")
        button_row(c, [("Draft description", self.draft_desc)])

        c = card(sf.inner, "File")
        row = tk.Frame(c, bg=COL["card"])
        row.pack(fill="x")
        self.file = LineField(row, "Figure file")
        self.file.pack(side="left", fill="x", expand=True)
        b.bind(self.file, "file")
        button(row, "Browse...", self.browse).pack(side="left", padx=6,
                                                   anchor="s")
        b.bind(self._pk(ComboField(c, "Position on page", ["top", "bottom"],
                                   width=10)), "position")

        c = card(sf.inner, "Figure check sheet")
        for key, label in M.FIGURE_CHECKS:
            b.bind(self._pk(CheckField(c, label)), f"checks.{key}")
        b.load(None)

    @staticmethod
    def _pk(w):
        w.pack(fill="x", pady=3)
        return w

    def figs(self):
        return self.m["figures"]

    def _row(self, i, f):
        n = sum(1 for k, _ in M.FIGURE_CHECKS if f["checks"].get(k))
        return (i + 1, f["title"], f"{n}/{len(M.FIGURE_CHECKS)}")

    def on_refresh(self, select=None):
        self.slide_f.set_options([("", "(none)")] + [
            (s["id"], f"{i}. {s['title']}") for i, s in
            enumerate(self.m["slides"], 1)])
        cur = select or (self.binder.item["id"] if self.binder.item in
                         self.figs() else None)
        self.tree.delete(*self.tree.get_children())
        for i, f in enumerate(self.figs()):
            self.tree.insert("", "end", iid=f["id"], values=self._row(i, f))
        if cur and any(f["id"] == cur for f in self.figs()):
            self.tree.selection_set(cur)
        else:
            self.binder.load(None)
        self.update_rec()

    def on_select(self, _e=None):
        sel = self.tree.selection()
        item = next((f for f in self.figs() if sel and f["id"] == sel[0]), None)
        if item is not self.binder.item:
            self.binder.load(item)
            self.update_rec()

    def item_changed(self, key):
        f = self.binder.item
        self.tree.item(f["id"], values=self._row(self.figs().index(f), f))
        if key in ("purpose", "data_nature"):
            self.update_rec()

    def update_rec(self):
        f = self.binder.item
        if not f:
            self.rec1.configure(text="")
            self.rec2.configure(text="")
            return
        p = f["purpose"]
        if p.startswith("Compare by numbers"):
            self.rec1.configure(text="→ Use a GRAPH (numbers are slow to "
                                "compare in a table).", fg=COL["ok"])
        elif p:
            self.rec1.configure(text="→ Keep a TABLE.", fg=COL["info"])
        else:
            self.rec1.configure(text="")
        rec = G.CHART_FOR_NATURE.get(f["data_nature"], "")
        self.rec2.configure(text=f"→ Recommended: {rec}" if rec and
                            p.startswith("Compare by numbers") else "",
                            fg=COL["ok"])

    def use_rec(self):
        f = self.binder.item
        if not f:
            return
        if f["purpose"] and not f["purpose"].startswith("Compare by numbers"):
            _set_emit(self.chart, "Table")
        else:
            rec = G.CHART_FOR_NATURE.get(f["data_nature"])
            if rec:
                _set_emit(self.chart, rec)

    def draft_desc(self):
        f = self.binder.item
        if f:
            _set_emit(self.desc, D.draft_figure_description(
                self.m, self.figs().index(f)))

    def browse(self):
        p = filedialog.askopenfilename(filetypes=[
            ("Figures", "*.pdf *.eps *.png *.jpg *.svg *.tif *.tiff"),
            ("All", "*.*")])
        if p:
            _set_emit(self.file, p)

    def add(self):
        f = M.new_figure()
        f["title"] = f"Figure {len(self.figs()) + 1}"
        self.figs().append(f)
        self.app.changed()
        self.on_refresh(select=f["id"])

    def delete(self):
        f = self.binder.item
        if f and messagebox.askyesno("Delete", "Delete this figure? Figure "
                                     "numbers in your text will NOT be "
                                     "renumbered automatically."):
            self.figs().remove(f)
            self.binder.load(None)
            self.app.changed()
            self.on_refresh()

    def move(self, d):
        f = self.binder.item
        L = self.figs()
        if f not in L:
            return
        i = L.index(f)
        if 0 <= i + d < len(L):
            L[i], L[i + d] = L[i + d], L[i]
            self.app.changed()
            self.on_refresh(select=f["id"])

    def export_style(self):
        w = simpledialog.askfloat("Figure style", "Final printed width of "
                                  "the figure (inches)?\n3.5 = one column, "
                                  "7.0 = full page width", initialvalue=3.5,
                                  minvalue=1.0, maxvalue=12.0, parent=self)
        if not w:
            return
        b = simpledialog.askfloat("Figure style", "Body-text font size of "
                                  "the journal (pt)?", initialvalue=10.0,
                                  minvalue=6.0, maxvalue=14.0, parent=self)
        if not b:
            return
        path = filedialog.asksaveasfilename(defaultextension=".mplstyle",
                                            initialfile="paperflow.mplstyle")
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(X.mplstyle(w, b))
            self.app.status(f"Style written to {path}")


# ==========================================================================
# Terminology
# ==========================================================================
class TerminologyPage(Page):
    key = "terminology"

    def build(self):
        c = card(self.body, "Glossary")
        fr, self.tree = make_tree(c, [("t", "Term (use this)"),
                                      ("d", "Definition"),
                                      ("a", "Avoid (synonyms)")],
                                  [200, 320, 260], height=8, stretch_col="d")
        fr.pack(fill="x")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        button_row(c, [("Add term", self.add), ("Delete", self.delete),
                       ("Add my Value / Trick / Problem", self.add_vtp),
                       ("Import from another paper\u2026", self.import_terms)])
        self.binder = ItemBinder(self.app, on_change=self.item_changed)
        ws = grid_fields(c, [lambda p: LineField(p, "Term"),
                             lambda p: LineField(p, "Definition"),
                             lambda p: LineField(p, "Avoid (comma separated)",
                                                 "e.g. for 'free layer': "
                                                 "storage layer, soft layer")],
                         cols=3)
        for w, k in zip(ws, ("term", "definition", "avoid")):
            self.binder.bind(w, k)
        self.binder.load(None)

        c = card(self.body, "Scan the manuscript")
        button_row(c, [("Scan now", self.scan, "primary")], pady=(0, 6))
        fr, self.res = make_tree(c, [("w", "Word"), ("n", "Count"),
                                     ("s", "Where"), ("v", "Verdict")],
                                 [220, 60, 300, 260], height=10,
                                 stretch_col="s")
        fr.pack(fill="x")
        self.res.tag_configure("bad", foreground=COL["fail"])
        self.res.tag_configure("good", foreground=COL["ok"])

    def gl(self):
        return self.m["glossary"]

    def on_refresh(self, select=None):
        cur = select if select is not None else (
            self.gl().index(self.binder.item) if self.binder.item in self.gl()
            else None)
        self.tree.delete(*self.tree.get_children())
        for i, g in enumerate(self.gl()):
            self.tree.insert("", "end", iid=str(i),
                             values=(g["term"], g["definition"], g["avoid"]))
        if cur is not None and cur < len(self.gl()):
            self.tree.selection_set(str(cur))
        else:
            self.binder.load(None)

    def on_select(self, _e=None):
        sel = self.tree.selection()
        item = self.gl()[int(sel[0])] if sel else None
        if item is not self.binder.item:
            self.binder.load(item)

    def item_changed(self, key):
        g = self.binder.item
        self.tree.item(str(self.gl().index(g)),
                       values=(g["term"], g["definition"], g["avoid"]))

    def add(self, term="", definition=""):
        self.gl().append({"term": term, "definition": definition, "avoid": ""})
        self.app.changed()
        self.on_refresh(select=len(self.gl()) - 1)

    def delete(self):
        if self.binder.item in self.gl():
            self.gl().remove(self.binder.item)
            self.binder.load(None)
            self.app.changed()
            self.on_refresh()

    def add_vtp(self):
        tp = self.m["three_point"]
        have = {g["term"].lower() for g in self.gl()}
        for k, lbl in (("value", "Value"), ("trick", "Trick"),
                       ("problem", "Solved problem")):
            if tp[k] and tp[k].lower() not in have:
                self.gl().append({"term": tp[k], "definition": lbl,
                                  "avoid": ""})
        self.app.changed()
        self.on_refresh()

    def import_terms(self):
        from .library import choose_paper
        path = choose_paper(self.winfo_toplevel(), exclude=self.app.path,
                            title="Import terms from which paper?")
        if not path:
            return
        other = M.load_project(path)
        have = {g["term"].strip().lower() for g in self.gl()}
        added = 0
        for g in other.get("glossary", []):
            if g.get("term", "").strip() and g["term"].strip().lower() not in have:
                self.gl().append(dict(g))
                added += 1
        self.app.changed()
        self.on_refresh()
        self.app.status(f"Imported {added} term(s) from "
                        f"'{M.display_title(other)}'.")

    def scan(self):
        self.res.delete(*self.res.get_children())
        secs = self.m["sections"]
        n = 0

        def where(word):
            out = []
            for s in secs:
                k = len(re.findall(rf"\b{re.escape(word)}\b", s["text"], re.I))
                if k:
                    out.append(f"{s['heading']} ({k})")
            return out

        for g in self.gl():
            if not g["term"].strip():
                continue
            w = where(g["term"])
            cnt = sum(int(x.rsplit("(", 1)[1][:-1]) for x in w)
            self.res.insert("", "end", iid=f"t{n}", values=(
                g["term"], cnt, ", ".join(w), "term" if cnt else
                "never used - is it the right word?"), tags=("good",))
            n += 1
            for syn in [x.strip() for x in g["avoid"].split(",") if x.strip()]:
                w = where(syn)
                cnt = sum(int(x.rsplit("(", 1)[1][:-1]) for x in w)
                if cnt:
                    self.res.insert("", "end", iid=f"t{n}", values=(
                        "  " + syn, cnt, ", ".join(w),
                        f"replace with '{g['term']}'"), tags=("bad",))
                    n += 1
        if not n:
            self.res.insert("", "end", values=("(add terms first)", "", "", ""))


# ==========================================================================
# Review
# ==========================================================================
class ReviewPage(Page):
    key = "review"

    def build(self):
        c = card(self.body, "Automatic checks",
                 "Double-click a row to jump to that stage.")
        button_row(c, [("Run all checks", self.run, "primary")], pady=(0, 6))
        fr, self.tree = make_tree(c, [("s", "Stage"), ("l", ""),
                                      ("m", "Finding")], [170, 30, 700],
                                  height=12, stretch_col="m")
        fr.pack(fill="x")
        for lvl, col in LEVEL_COLOR.items():
            self.tree.tag_configure(lvl, foreground=col)
        self.tree.bind("<Double-1>", self.jump)
        self.summary = tk.Label(c, text="", bg=COL["card"], anchor="w",
                                font="PF.body_b")
        self.summary.pack(fill="x", pady=(6, 0))

        c = card(self.body, "Reviewer's-eye checklist",
                 "Read the paper as a busy, possibly non-expert reviewer: "
                 "abstract → introduction (second-to-last paragraph) → "
                 "evaluation. Tick only what is true.")
        for key, label in M.REVIEWER_CHECKS:
            cf = CheckField(c, label)
            cf.pack(fill="x", pady=1)
            self.bind_path(cf, f"review.checks.{key}")

        c = card(self.body, "Feedback log (co-authors, supervisor, "
                 "reviewers)")
        fr, self.rt = make_tree(c, [("d", "Date"), ("f", "From"),
                                    ("c", "Comment"), ("r", "Resolved")],
                                [90, 120, 500, 70], height=6, stretch_col="c")
        fr.pack(fill="x")
        self.rt.bind("<<TreeviewSelect>>", self.on_select)
        button_row(c, [("Add comment", self.add), ("Delete", self.delete)])
        self.binder = ItemBinder(self.app, on_change=self.item_changed)
        ws = grid_fields(c, [lambda p: LineField(p, "Date"),
                             lambda p: LineField(p, "From")])
        self.binder.bind(ws[0], "date")
        self.binder.bind(ws[1], "who")
        f = TextField(c, "Comment", height=3)
        f.pack(fill="x", pady=3)
        self.binder.bind(f, "comment")
        f = TextField(c, "Response / action taken", height=3)
        f.pack(fill="x", pady=3)
        self.binder.bind(f, "response")
        cf = CheckField(c, "Resolved")
        cf.pack(fill="x")
        self.binder.bind(cf, "resolved")
        self.binder.load(None)

    def rounds(self):
        return self.m["review"]["rounds"]

    def run(self):
        self.tree.delete(*self.tree.get_children())
        res = C.run_all_checks(self.m)
        order = {"fail": 0, "warn": 1, "info": 2, "ok": 3}
        res.sort(key=lambda r: order[r[1]])
        for i, (st, lvl, msg) in enumerate(res):
            self.tree.insert("", "end", iid=f"{i}|{st}", tags=(lvl,),
                             values=(G.stage_title(st),
                                     C.LEVEL_ICON[lvl], msg))
        cnt = {l: sum(1 for r in res if r[1] == l) for l in order}
        self.summary.configure(text=f"{cnt['fail']} problem(s), {cnt['warn']} "
                               f"warning(s), {cnt['info']} note(s)",
                               fg=COL["fail"] if cnt["fail"] else
                               COL["warn"] if cnt["warn"] else COL["ok"])

    def jump(self, _e=None):
        sel = self.tree.selection()
        if sel:
            self.app.show(sel[0].split("|", 1)[1])

    def on_refresh(self, select=None):
        cur = select if select is not None else (
            self.rounds().index(self.binder.item)
            if self.binder.item in self.rounds() else None)
        self.rt.delete(*self.rt.get_children())
        for i, r in enumerate(self.rounds()):
            self.rt.insert("", "end", iid=str(i), values=self._row(r))
        if cur is not None and cur < len(self.rounds()):
            self.rt.selection_set(str(cur))
        else:
            self.binder.load(None)
        self.run()

    @staticmethod
    def _row(r):
        return (r["date"], r["who"], r["comment"].replace("\n", " ")[:120],
                "✔" if r.get("resolved") else "")

    def on_select(self, _e=None):
        sel = self.rt.selection()
        item = self.rounds()[int(sel[0])] if sel else None
        if item is not self.binder.item:
            self.binder.load(item)

    def item_changed(self, key):
        r = self.binder.item
        self.rt.item(str(self.rounds().index(r)), values=self._row(r))

    def add(self):
        import datetime as _dt
        self.rounds().append({"date": _dt.date.today().isoformat(), "who": "",
                              "comment": "", "response": "", "resolved": False})
        self.app.changed()
        self.on_refresh(select=len(self.rounds()) - 1)

    def delete(self):
        if self.binder.item in self.rounds():
            self.rounds().remove(self.binder.item)
            self.binder.load(None)
            self.app.changed()
            self.on_refresh()


# ==========================================================================
# Submission
# ==========================================================================
class SubmissionPage(Page):
    key = "submission"

    def build(self):
        c = card(self.body, "Status")
        ws = grid_fields(c, [lambda p: ComboField(p, "Status", M.STATUS_OPTIONS),
                             lambda p: LineField(p, "Submitted on (YYYY-MM-DD)"),
                             lambda p: LineField(p, "Journal"),
                             lambda p: LineField(p, "Abstract word limit")],
                         cols=4)
        for w, k in zip(ws, ("status", "submitted_on", "journal",
                             "abstract_word_limit")):
            self.bind_path(w, f"meta.{k}")

        c = card(self.body, "Submission checklist")
        self.cl_frame = tk.Frame(c, bg=COL["card"])
        self.cl_frame.pack(fill="x")
        row = tk.Frame(c, bg=COL["card"])
        row.pack(fill="x", pady=(6, 0))
        self.new_item = LineField(row, "")
        self.new_item.pack(side="left", fill="x", expand=True)
        button(row, "Add item", self.add_item).pack(side="left", padx=6)

        c = card(self.body, "Highlights",
                 "Drafted from the Value, the Trick + Effect sentence and the "
                 "evaluation, so the message stays identical everywhere.")
        self.hl = TextField(c, height=5)
        self.hl.pack(fill="x")
        self.bind_path(self.hl, "submission.highlights")
        button_row(c, [("Draft highlights", lambda: _set_emit(
            self.hl, D.draft_highlights(self.m)))])

        c = card(self.body, "Cover letter")
        self.cover = TextField(c, height=16)
        self.cover.pack(fill="x")
        self.bind_path(self.cover, "submission.cover_letter")
        button_row(c, [("Draft from the logic design", self.draft_cover),
                       ("Save as .txt", self.save_cover)])

        c = card(self.body, "Suggested reviewers / notes to the editor")
        f = TextField(c, height=3)
        f.pack(fill="x")
        self.bind_path(f, "submission.reviewers")

        c = card(self.body, "Export")
        button_row(c, [("Overleaf package (.zip)",
                        lambda: self.app.export("overleaf"), "primary")])
        button_row(c, [("Manuscript (.docx)", lambda: self.app.export("docx")),
                       ("Manuscript (.tex)", lambda: self.app.export("tex")),
                       ("Manuscript (.md)", lambda: self.app.export("md"))])
        button_row(c, [("Slides (.pptx)", lambda: self.app.export("pptx")),
                       ("Logic-design report (.md)",
                        lambda: self.app.export("report"))])

    def on_refresh(self):
        for w in self.cl_frame.winfo_children():
            w.destroy()
        for i, it in enumerate(self.m["submission"]["checklist"]):
            row = tk.Frame(self.cl_frame, bg=COL["card"])
            row.pack(fill="x")
            cf = CheckField(row, it["item"])
            cf.set(it["done"])
            cf.on_change = lambda v, it=it: (it.__setitem__("done", v),
                                             self.app.changed())
            cf.pack(side="left", fill="x", expand=True)
            button(row, "✕", lambda i=i: self.remove_item(i),
                   "subtle").pack(side="right")

    def add_item(self):
        t = self.new_item.get().strip()
        if t:
            self.m["submission"]["checklist"].append({"item": t, "done": False})
            self.new_item.set("")
            self.app.changed()
            self.on_refresh()

    def remove_item(self, i):
        del self.m["submission"]["checklist"][i]
        self.app.changed()
        self.on_refresh()

    def draft_cover(self):
        if self.cover.get().strip() and not messagebox.askyesno(
                "Overwrite?", "Replace the current cover letter with a new "
                "draft?"):
            return
        _set_emit(self.cover, D.draft_cover_letter(self.m))

    def save_cover(self):
        path = self.app.ask_save(".txt", "Text", "_cover_letter")
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.m["submission"]["cover_letter"])
            self.app.status(f"Cover letter saved to {path}")
