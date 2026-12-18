"""A window for one paper. Several can be open at the same time; the
Library window (library.py) is the application's root window."""
from __future__ import annotations

import os
import re
import sys
import tkinter as tk
from tkinter import filedialog

from . import checks as C
from . import dialogs as messagebox
from . import export as X
from . import guide as G
from . import model as M
from .pages_a import DashboardPage, LogicPage, SlidesPage, ThreePointPage, TitlePage
from .pages_b import (AbstractPage, FiguresPage, IntroPage, ManuscriptPage,
                      ReviewPage, SubmissionPage, TerminologyPage)
from .library import accel
from .widgets import (COL, MIN_H, MIN_W, SIDEBAR_ACCEL, SIDEBAR_KEY,
                      PillButton, Responsive, Rounded, remembered_sidebar,
                      SidebarItem, round_rect)

APP_NAME = "PaperFlow"
PAGE_CLASSES = {c.key: c for c in (
    DashboardPage, ThreePointPage, LogicPage, TitlePage, SlidesPage,
    AbstractPage, IntroPage, ManuscriptPage, FiguresPage, TerminologyPage,
    ReviewPage, SubmissionPage)}
AUTOSAVE_DELAY_MS = 1500   # save shortly after you stop typing


class ProjectWindow(tk.Toplevel):
    def __init__(self, library, path: str):
        self.model = M.load_project(path)
        super().__init__(library)
        self.library, self.path = library, path
        self.geometry("1360x880")
        self.minsize(MIN_W, MIN_H)
        self.configure(bg=COL["bg"])
        self.dirty = False
        self.pages: dict = {}
        self.current: str | None = None
        self._prog_job = self._save_job = None
        self.preview_window = None
        self._build_menu()
        self._build_layout()
        self.protocol("WM_DELETE_WINDOW", self.close)
        mod = "Command" if sys.platform == "darwin" else "Control"
        for key, fn in (("s", self.save), ("w", self.close),
                        ("m", self.iconify),
                        ("l", self.library.show_library),
                        ("n", self.library.new_paper),
                        ("P", self.open_preview)):
            self.bind(f"<{mod}-{key}>", lambda e, fn=fn: (fn(), "break")[1])
        self.show("dashboard")
        self._update_title()
        self.status(f"Saved automatically in {os.path.dirname(path)}")

    # ------------------------------------------------------------------ ui
    def _build_menu(self):
        mb = tk.Menu(self)
        fm = tk.Menu(mb, tearoff=0)
        fm.add_command(label="New Paper", accelerator=accel("N"),
                       command=self.library.new_paper)
        fm.add_command(label="Library", accelerator=accel("L"),
                       command=self.library.show_library)
        fm.add_separator()
        fm.add_command(label="Save", accelerator=accel("S"), command=self.save)
        fm.add_command(label="Save a Copy As\u2026", command=self.save_copy)
        fm.add_command(label="Show on iPhone\u2026",
                       command=self.library.show_phone)
        fm.add_separator()
        em = tk.Menu(fm, tearoff=0)
        em.add_command(label="Manuscript, Word (.docx)",
                       command=lambda: self.export("docx"))
        em.add_command(label="Overleaf package (.zip)",
                       command=lambda: self.export("overleaf"))
        em.add_command(label="Manuscript, LaTeX (.tex)",
                       command=lambda: self.export("tex"))
        em.add_command(label="Manuscript, Markdown (.md)",
                       command=lambda: self.export("md"))
        em.add_separator()
        em.add_command(label="Slides, PowerPoint (.pptx)",
                       command=lambda: self.export("pptx"))
        em.add_command(label="Slides, outline (.md)",
                       command=lambda: self.export("slides_md"))
        em.add_command(label="Logic-design report (.md)",
                       command=lambda: self.export("report"))
        fm.add_cascade(label="Export", menu=em)
        fm.add_separator()
        fm.add_command(label="Close Paper", accelerator=accel("W"),
                       command=self.close)
        if sys.platform != "darwin":
            fm.add_command(label="Quit PaperFlow",
                           command=self.library.quit_all)
        mb.add_cascade(label="File", menu=fm)
        gm = tk.Menu(mb, tearoff=0)
        for key, name in G.STAGES:
            gm.add_command(label=name, command=lambda k=key: self.show(k))
        gm.add_separator()
        gm.add_command(label="Next step", command=self.go_next)
        mb.add_cascade(label="Go", menu=gm)
        vm = tk.Menu(mb, tearoff=0)
        vm.add_command(label="Manuscript Preview", accelerator=accel("Shift-P") if sys.platform == "darwin" else "Ctrl+Shift+P",
                       command=self.open_preview)
        vm.add_separator()
        vm.add_command(label="Hide or Show Sidebar", accelerator=SIDEBAR_ACCEL,
                       command=lambda: self.responsive.toggle_hidden())
        mb.add_cascade(label="View", menu=vm)
        wm = tk.Menu(mb, tearoff=0)
        wm.configure(postcommand=lambda: self.library._fill_win_menu(wm, self))
        mb.add_cascade(label="Window", menu=wm)
        hm = tk.Menu(mb, tearoff=0)
        hm.add_command(label="The Method (full guide)",
                       command=lambda: self.read_method(self.current))
        hm.add_command(label="About the method", command=self.about)
        mb.add_cascade(label="Help", menu=hm)
        self.config(menu=mb)

    def _build_layout(self):
        side = tk.Frame(self, bg=COL["side"], width=264)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        sep = tk.Frame(self, bg=COL["separator"], width=1)
        sep.pack(side="left", fill="y")
        brand = tk.Frame(side, bg=COL["side"])
        brand.pack(fill="x", padx=16, pady=(18, 10))
        logo = tk.Canvas(brand, width=34, height=34, bg=COL["side"],
                         highlightthickness=0)
        round_rect(logo, 1, 1, 33, 33, 9, fill=COL["accent"],
                   outline=COL["accent"])
        logo.create_text(17, 17, text="\u270E", fill="white", font="PF.headline")
        logo.pack(side="left")
        bt = tk.Frame(brand, bg=COL["side"])
        bt.pack(side="left", padx=10)
        tk.Label(bt, text="PaperFlow", bg=COL["side"], fg=COL["text"],
                 font="PF.headline", anchor="w").pack(fill="x")
        tk.Label(bt, text="Logic \u2192 Slides \u2192 Paper", bg=COL["side"],
                 fg=COL["muted"], font="PF.caption", anchor="w").pack(fill="x")
        PillButton(side, "\u2039  Library", self.library.show_library,
                   "plain").pack(anchor="w", padx=12, pady=(0, 4))

        self.nav = {}
        for phase, keys in G.PHASES:
            if phase:
                tk.Label(side, text=phase, bg=COL["side"], fg=COL["tertiary"],
                         font="PF.caption_b", anchor="w").pack(
                    fill="x", padx=20, pady=(10, 2))
            for key in keys:
                glyph, color = G.ICONS[key]
                item = SidebarItem(side, G.stage_title(key), glyph, color,
                                   lambda k=key: self.show(k))
                item.pack(fill="x")
                self.nav[key] = item
        tk.Frame(side, bg=COL["side"]).pack(fill="both", expand=True)

        nb = Rounded(side, fill=COL["card"], outline=COL["separator"],
                     radius=12, padx=14, pady=12)
        nb.pack(fill="x", padx=12, pady=(0, 8))
        tk.Label(nb.inner, text="UP NEXT", bg=COL["card"], fg=COL["tertiary"],
                 font="PF.caption_b", anchor="w").pack(fill="x")
        self.next_name = tk.Label(nb.inner, text="", bg=COL["card"],
                                  fg=COL["text"], font="PF.body_b", anchor="w")
        self.next_name.pack(fill="x", pady=(1, 8))
        PillButton(nb.inner, "Continue  \u203a", self.go_next,
                   "primary").pack(anchor="w")
        foot = tk.Frame(side, bg=COL["side"])
        foot.pack(fill="x", padx=14, pady=(0, 14))
        # short window: drop the "Up next" box so Save stays visible
        self._next_box, self._next_shown = nb, True

        def fit_side(e):
            if self._next_shown:
                need = foot.winfo_y() + foot.winfo_reqheight() + 14
                if foot.winfo_y() > 0 and need > e.height:
                    self._need_h = need
                    self._next_shown = False
                    nb.pack_forget()
            elif e.height >= getattr(self, "_need_h", 0):
                self._next_shown = True
                nb.pack(fill="x", padx=12, pady=(0, 8), before=foot)
        side.bind("<Configure>", lambda e: fit_side(e) if e.widget is side
                  else None, add="+")
        self.save_lbl = tk.Label(foot, text="", bg=COL["side"],
                                 fg=COL["muted"], font="PF.caption", anchor="w")
        self.save_lbl.pack(side="left")
        PillButton(foot, "Save", self.save, "normal").pack(side="right")

        right = tk.Frame(self, bg=COL["bg"])
        right.pack(side="left", fill="both", expand=True)
        self.content = tk.Frame(right, bg=COL["bg"])
        self.content.pack(fill="both", expand=True)
        self.statusbar = tk.Label(right, text="", bg=COL["bg"],
                                  fg=COL["tertiary"], font="PF.caption",
                                  anchor="w", padx=24, pady=4)
        self.statusbar.pack(fill="x", side="bottom")
        # half screen or Split View: the stage list folds into a menu button
        hidden, remember = remembered_sidebar("paper")
        self.responsive = Responsive(self, side, sep, right, breakpoint=900,
                                     hidden=hidden, on_user=remember)
        self.bind(SIDEBAR_KEY, lambda e: (self.responsive.toggle_hidden(),
                                          "break")[1])

    def _paint_nav(self):
        prog = C.stage_progress(self.model)
        for key, item in self.nav.items():
            item.update_state(key == self.current, prog.get(key, 0))
        self.next_name.configure(text=G.stage_title(self.next_stage()))

    # ------------------------------------------------------------ navigation
    def show(self, key: str):
        if key not in PAGE_CLASSES:
            return
        if self.current and self.current in self.pages:
            self.pages[self.current].pack_forget()
        if key not in self.pages:
            self.pages[key] = PAGE_CLASSES[key](self, self.content)
        page = self.pages[key]
        page.refresh()
        page.pack(fill="both", expand=True)
        for sf in (getattr(page, "sf", None), getattr(page, "outer", None)):
            if sf is not None:
                sf.to_top()
        self.current = key
        self._paint_nav()
        self.responsive.hide_overlay()

    def next_stage(self) -> str:
        prog = C.stage_progress(self.model)
        for key, _ in G.STAGES[1:]:
            if prog.get(key, 0) < 0.999:
                return key
        return "submission"

    def go_next(self):
        self.show(self.next_stage())

    def read_method(self, stage=None):
        from .method_guide import STAGE_CHAPTER
        self.library.show_method(STAGE_CHAPTER.get(stage or "", None))

    def open_preview(self):
        from .preview import PreviewWindow
        if self.preview_window is not None:
            self.preview_window.deiconify()
            self.preview_window.lift()
            return
        self.preview_window = PreviewWindow(self)

    def reload_pages(self):
        """Show the paper's data again in every page already built (after a
        change made on the iPhone). Fields that did not change keep their
        cursor and undo history."""
        for page in self.pages.values():
            page.refresh()
            b = getattr(page, "binder", None)
            if b is not None:
                b.reload()
        self._update_title()
        self._paint_nav()

    def refresh_current(self):
        if self.current in self.pages:
            self.pages[self.current].refresh()
        self._paint_nav()

    # ------------------------------------------------------------ state
    def changed(self):
        if not self.dirty:
            self.dirty = True
            self._update_title()
        if self._prog_job:
            self.after_cancel(self._prog_job)
        self._prog_job = self.after(700, self._paint_nav)
        if self._save_job:
            self.after_cancel(self._save_job)
        self._save_job = self.after(AUTOSAVE_DELAY_MS, self.save)
        if self.preview_window is not None:
            self.preview_window.update_from(self.model)

    def _update_title(self):
        self.title(f"{M.display_title(self.model)} \u2014 {APP_NAME}")
        if hasattr(self, "save_lbl"):
            self.save_lbl.configure(
                text="\u25CF  Editing" if self.dirty else "\u2713  Saved",
                fg=COL["warn"] if self.dirty else COL["muted"])

    def status(self, msg: str):
        self.statusbar.configure(text=msg)

    def save(self) -> bool:
        if self._save_job:
            self.after_cancel(self._save_job)
            self._save_job = None
        try:
            M.save_project(self.path, self.model)
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"Could not save:\n{exc}",
                                 parent=self)
            return False
        self.dirty = False
        self._update_title()
        self.library.refresh_soon()
        return True

    def save_copy(self):
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=M.FILE_SUFFIX,
            initialfile=self._slug() + M.FILE_SUFFIX,
            filetypes=[("PaperFlow paper", "*.paper.json")])
        if path:
            if not path.endswith(M.FILE_SUFFIX):
                path = re.sub(r"\.json$", "", path) + M.FILE_SUFFIX
            M.save_project(path, dict(self.model))
            self.status(f"Copy saved to {path}")

    def close(self, save=True, notify=True):
        if save and self.dirty:
            self.save()
        self.destroy()
        if notify:
            self.library.window_closed(self)

    def _slug(self) -> str:
        t = M.chosen_title(self.model) or "paper"
        s = re.sub(r"[^A-Za-z0-9]+", "_", t).strip("_")[:40]
        return s or "paper"

    def ask_save(self, ext: str, kind: str, suffix: str = "") -> str:
        return filedialog.asksaveasfilename(
            parent=self,
            defaultextension=ext, initialfile=self._slug() + suffix + ext,
            filetypes=[(kind, "*" + ext), ("All", "*.*")])

    def export(self, what: str):
        m = self.model
        try:
            if what == "docx":
                try:
                    import docx  # noqa: F401
                except ImportError:
                    messagebox.showerror(APP_NAME, "Word export needs "
                                         "python-docx:\n\n  pip install "
                                         "python-docx")
                    return
                p = self.ask_save(".docx", "Word")
                if p:
                    X.manuscript_docx(m, p)
            elif what == "overleaf":
                from .latex import overleaf_zip
                p = self.ask_save(".zip", "Overleaf package", "_overleaf")
                if p:
                    warn = overleaf_zip(m, p)
                    msg = ("Overleaf package saved.\n\nIn Overleaf: New "
                           "Project > Upload Project, choose this .zip.")
                    if warn:
                        msg += "\n\nMissing files:\n" + "\n".join(warn)
                    messagebox.showinfo(APP_NAME, msg, parent=self)
            elif what == "pptx":
                try:
                    import pptx  # noqa: F401
                except ImportError:
                    messagebox.showerror(APP_NAME, "PowerPoint export needs "
                                         "python-pptx:\n\n  pip install "
                                         "python-pptx")
                    return
                p = self.ask_save(".pptx", "PowerPoint", "_slides")
                if p:
                    X.slides_pptx(m, p)
            else:
                ext, fn, suf = {
                    "tex": (".tex", X.manuscript_latex, ""),
                    "md": (".md", X.manuscript_markdown, ""),
                    "slides_md": (".md", X.slides_markdown, "_slides"),
                    "report": (".md", X.logic_report_markdown, "_logic"),
                }[what]
                p = self.ask_save(ext, ext[1:].upper(), suf)
                if p:
                    with open(p, "w", encoding="utf-8") as fh:
                        fh.write(fn(m))
            if p:
                self.status(f"Exported {p}")
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror(APP_NAME, f"Export failed:\n{exc}")

    def about(self):
        messagebox.showinfo(
            "About PaperFlow",
            "PaperFlow guides a manuscript through the 'Easy and Lazy "
            "Technical Writing' method of A. K. Sugiyama (IEEE SPS "
            "Distinguished Lecture):\n\n"
            "1. 3-Point Analysis: Value, Trick, Problem\n"
            "2. Logical structure: forward/backward triangles\n"
            "3. Title = Value + conjunction + Trick\n"
            "4. Slide first: page allocation and order of preparation\n"
            "5. Abstract in four pieces\n"
            "6. Introduction designed backwards\n"
            "7. Grow every slide into a section\n"
            "8. Tables to figures; describe figures\n"
            "9-11. Terminology, review, submission.\n\n"
            "Projects are plain JSON files (*.paper.json), autosaved every "
            "minute once saved, with a .bak of the previous version.")


def main(argv=None):
    from .library import LibraryWindow
    argv = sys.argv[1:] if argv is None else argv
    if "--make-shortcut" in argv:
        from . import shortcut
        for p in shortcut.create():
            print("Created", p)
        return
    lib = LibraryWindow()
    if argv and os.path.exists(argv[0]):
        lib.open_paper(os.path.abspath(argv[0]))
    lib.mainloop()


if __name__ == "__main__":
    main()
