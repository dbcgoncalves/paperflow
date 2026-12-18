"""Paper library: storage on disk and the Library (home) window.

All papers live as ``*.paper.json`` files in one library folder (by
default ``~/Documents/PaperFlow Library``; it can be moved, e.g. to iCloud
Drive). Settings are kept in ``~/.paperflow/settings.json``.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from . import checks as C
from . import guide as G
from . import model as M
from . import updater
from .widgets import (COL, IS_MAC, LineField, PillButton, Rounded, ScrollFrame,
                      SidebarItem, WrapLabel, draw_ring, init_theme, pill,
                      round_rect, MIN_W, MIN_H, Responsive,
                      SIDEBAR_ACCEL, SIDEBAR_KEY, remembered_sidebar)

SETTINGS_FILE = Path.home() / ".paperflow" / "settings.json"
DEFAULT_LIBRARY = Path.home() / "Documents" / "PaperFlow Library"
EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / \
    "example_blue_LED.paper.json"

ACTIVE = {"Logic design", "Slides", "Drafting", "Internal review",
          "Ready to submit"}
SUBMITTED = {"Submitted", "Under review", "Revision"}

FILTERS = [  # key, label, glyph, colour
    ("all", "All Papers", "▤", "#8E8E93"),
    ("active", "In Progress", "✎", "#007AFF"),
    ("submitted", "Submitted", "➤", "#5856D6"),
    ("accepted", "Accepted", "✓", "#34C759"),
    ("archived", "Archived", "▣", "#A2845E"),
]


# ==========================================================================
# macOS integration
# ==========================================================================
MOD = "Command" if IS_MAC else "Control"


def accel(key: str) -> str:
    """Menu accelerator text in the platform's style."""
    return f"Command-{key}" if IS_MAC else f"Ctrl+{key}"


def install_mac_events(root) -> None:
    """Answer the requests macOS (Dock, Cmd+Q, window managers such as
    DockDoor) sends to an app. Tk only handles them if these exist."""
    root.createcommand("tk::mac::Quit", root.quit_all)
    root.createcommand("tk::mac::ReopenApplication", root.reopen)
    root.createcommand("tk::mac::ShowPreferences", root.show_library)
    root.createcommand("::tk::mac::OpenDocument",
                       lambda *paths: [root.open_paper(p) for p in paths
                                       if str(p).endswith(M.FILE_SUFFIX)])


# ==========================================================================
# storage
# ==========================================================================
def load_settings() -> dict:
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_settings(s: dict) -> None:
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(s, indent=2), encoding="utf-8")


def library_dir() -> Path:
    d = Path(load_settings().get("library") or DEFAULT_LIBRARY)
    d.mkdir(parents=True, exist_ok=True)
    return d


def set_library_dir(path: str) -> None:
    s = load_settings()
    s["library"] = path
    save_settings(s)


def _slug(text: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
    return s[:40] or "paper"


def new_paper_path(title: str = "") -> Path:
    d = library_dir()
    base = _slug(title or "untitled-paper")
    p = d / f"{base}{M.FILE_SUFFIX}"
    n = 2
    while p.exists():
        p = d / f"{base}-{n}{M.FILE_SUFFIX}"
        n += 1
    return p


def scan() -> list[dict]:
    """Every paper in the library with its data (or the load error)."""
    out = []
    for f in sorted(library_dir().glob("*" + M.FILE_SUFFIX)):
        entry = {"path": str(f), "mtime": f.stat().st_mtime}
        try:
            entry["data"] = M.load_project(str(f))
        except Exception as exc:  # noqa: BLE001
            entry["error"] = str(exc)
        out.append(entry)
    return out


def category(p: dict) -> str:
    if p["meta"].get("archived"):
        return "archived"
    st = p["meta"].get("status", "")
    if st == "Accepted":
        return "accepted"
    if st in SUBMITTED:
        return "submitted"
    return "active"  # includes Rejected (to be resubmitted)


def status_colors(p: dict) -> tuple[str, str]:
    if p["meta"].get("archived"):
        return COL["muted"], "#ECECEF"
    st = p["meta"].get("status", "")
    if st == "Accepted":
        return COL["ok"], "#E3F6E8"
    if st == "Rejected":
        return COL["fail"], "#FDE7E9"
    if st in SUBMITTED:
        return "#B25F00", "#FFF1DD"
    return COL["accent"], COL["accent_soft"]


def overall_progress(p: dict) -> float:
    prog = C.stage_progress(p)
    vals = [prog.get(k, 0) for k, _ in G.STAGES[1:]]
    return sum(vals) / len(vals)


def ago(ts: float) -> str:
    d = _dt.datetime.now() - _dt.datetime.fromtimestamp(ts)
    s = d.total_seconds()
    if s < 60:
        return "just now"
    if s < 3600:
        return f"{int(s // 60)} min ago"
    if s < 86400:
        return f"{int(s // 3600)} h ago"
    if s < 2 * 86400:
        return "yesterday"
    if s < 7 * 86400:
        return f"{int(s // 86400)} days ago"
    return _dt.datetime.fromtimestamp(ts).strftime("%d %b %Y")


def reveal(path: str) -> None:
    try:
        if IS_MAC:
            subprocess.run(["open", "-R", path], check=False)
        elif sys.platform.startswith("win"):
            subprocess.run(["explorer", "/select,", os.path.normpath(path)],
                           check=False)
        else:
            subprocess.run(["xdg-open", os.path.dirname(path)], check=False)
    except OSError:
        pass


# ==========================================================================
# paper card
# ==========================================================================
class PaperCard(Rounded):
    def __init__(self, parent, entry, on_select, on_open):
        super().__init__(parent, fill=COL["card"], outline=COL["separator"],
                         radius=14, padx=16, pady=14)
        self.entry = entry
        inner = self.inner
        if "error" in entry:
            tk.Label(inner, text=os.path.basename(entry["path"]),
                     bg=COL["card"], font="PF.headline", anchor="w").pack(fill="x")
            WrapLabel(inner, "Could not read this file: " + entry["error"],
                      bg=COL["card"], fg=COL["fail"],
                      font="PF.caption").pack(fill="x")
        else:
            p = entry["data"]
            top = tk.Frame(inner, bg=COL["card"])
            top.pack(fill="x")
            fg, bg = status_colors(p)
            label = "Archived" if p["meta"].get("archived") else \
                p["meta"].get("status") or "Logic design"
            pill(top, label, fg, bg).pack(side="left")
            ring = tk.Canvas(top, width=30, height=30, bg=COL["card"],
                             highlightthickness=0)
            v = overall_progress(p)
            draw_ring(ring, 15, 15, 11, v, COL["fill"], COL["accent"], width=4,
                      done_fill=COL["green"])
            ring.pack(side="right")
            self.title_lbl = WrapLabel(inner, M.display_title(p),
                                       bg=COL["card"], font="PF.headline")
            self.title_lbl.pack(fill="x", pady=(10, 2))
            j = p["meta"].get("journal") or "No target journal yet"
            tk.Label(inner, text=j, bg=COL["card"], fg=COL["muted"],
                     font="PF.callout", anchor="w").pack(fill="x")
            foot = tk.Frame(inner, bg=COL["card"])
            foot.pack(fill="x", pady=(12, 0))
            tk.Label(foot, text="Edited " + ago(entry["mtime"]),
                     bg=COL["card"], fg=COL["tertiary"],
                     font="PF.caption").pack(side="left")
            d = C.days_left(p["meta"].get("deadline", ""))
            if d is not None and category(p) == "active":
                tk.Label(foot, text=(f"{d} days left" if d >= 0 else
                                     f"{-d} days overdue"),
                         bg=COL["card"],
                         fg=COL["fail"] if d < 7 else COL["tertiary"],
                         font="PF.caption_b").pack(side="right")
        self._bind_all(self, on_select, on_open)

    def _bind_all(self, w, on_select, on_open):
        w.bind("<Button-1>", lambda e: on_select(self.entry["path"]), add="+")
        w.bind("<Double-Button-1>", lambda e: on_open(self.entry["path"]),
               add="+")
        for c in w.winfo_children():
            self._bind_all(c, on_select, on_open)

    def set_selected(self, on: bool):
        self.set_style(outline=COL["accent"] if on else COL["separator"],
                       border=2.5 if on else 1)


# ==========================================================================
# Library window (the application's root window)
# ==========================================================================
class LibraryWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PaperFlow Library")
        self.geometry("1280x820")
        self.minsize(MIN_W, MIN_H)
        self.configure(bg=COL["bg"])
        init_theme(self)
        try:  # app icon for every window (and the Dock on macOS)
            self._icon = tk.PhotoImage(
                file=str(Path(__file__).resolve().parent / "assets" / "icon.png"))
            self.iconphoto(True, self._icon)
        except tk.TclError:
            pass
        self.windows: dict = {}          # path -> ProjectWindow
        self.filter, self.selected = "all", None
        self.entries: list = []
        self.cards: dict = {}
        self._cols = 0
        self._refresh_job = None
        self._build_menu()
        self._build()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        install_mac_events(self)
        for key, fn in (("n", self.new_paper), ("w", self.on_close),
                        ("m", self.iconify)):
            self.bind(f"<{MOD}-{key}>", lambda e, fn=fn: (fn(), "break")[1])
        from .phone import PhoneServer
        from .phone_views import PaperFlowPhone
        self._ui_q: queue.Queue = queue.Queue()
        self._poll_phone_changes()
        self.phone = PhoneServer(PaperFlowPhone(ui=self))
        if self.phone.settings.get("autostart"):
            self.phone.start()
        self._phone_dialog = None
        from .offline import Keeper
        self.offline = Keeper(self)
        self.refresh()
        self.after(1200, self.check_updates)
        self.after(2500, self._refresh_shortcuts)

    def _refresh_shortcuts(self):
        """After an update, rebuild an old-style Mac shortcut so PaperFlow
        runs as its own app (needed by the Dock and DockDoor)."""
        from . import shortcut
        try:
            rebuilt = shortcut.refresh_if_outdated()
        except Exception:  # noqa: BLE001
            rebuilt = []
        if rebuilt:
            messagebox.showinfo(
                "PaperFlow", "The PaperFlow shortcut was updated so that "
                "macOS, the Dock and window tools such as DockDoor see "
                "PaperFlow as its own app.\n\nQuit PaperFlow (Cmd+Q) and "
                "open it again from the shortcut to use it.", parent=self)

    # ------------------------------------------------------------- updates
    def check_updates(self, manual=False):
        if manual and not updater.is_git_install():
            messagebox.showinfo(
                "PaperFlow", "This copy was not installed with git, so it "
                "cannot update itself.\n\nInstall it once with:\n  git clone "
                "<repository URL>\nand it will update when you open it.",
                parent=self)
            return
        if manual:
            self.version_lbl.configure(text="Checking for updates\u2026")
        updater.check_async(self, lambda r: self._update_result(r, manual))

    def _update_result(self, res, manual):
        self.version_lbl.configure(text="Version " + updater.version(short=True))
        st = res["state"]
        if st == "available":
            self._show_banner(res)
        elif manual and st == "current":
            messagebox.showinfo("PaperFlow", "PaperFlow is up to date.",
                                parent=self)
        elif manual and st in ("offline", "error"):
            messagebox.showwarning(
                "PaperFlow", "Could not reach GitHub to check for updates."
                "\n\n" + res.get("detail", ""), parent=self)

    def _show_banner(self, res):
        for w in self.banner_host.winfo_children():
            w.destroy()
        box = Rounded(self.banner_host, fill=COL["accent_soft"], radius=12,
                      padx=16, pady=10)
        box.pack(fill="x", padx=(22, 22), pady=(0, 12))
        b = box.inner
        n = res["count"]
        txt = tk.Frame(b, bg=COL["accent_soft"])
        txt.pack(side="left", fill="x", expand=True)
        tk.Label(txt, text=f"\u2B07  A new version of PaperFlow is available "
                 f"({n} change{'s' if n != 1 else ''})", bg=COL["accent_soft"],
                 fg=COL["text"], font="PF.body_b", anchor="w").pack(fill="x")
        if res.get("changes"):
            WrapLabel(txt, "; ".join(res["changes"][:4]),
                      bg=COL["accent_soft"], fg=COL["muted"],
                      font="PF.caption").pack(fill="x")
        PillButton(b, "Later", lambda: [w.destroy() for w in
                                        self.banner_host.winfo_children()],
                   "plain").pack(side="right")
        PillButton(b, "Update and Restart", self.apply_update,
                   "primary").pack(side="right", padx=8)

    def apply_update(self):
        self.version_lbl.configure(text="Updating\u2026")
        self.update_idletasks()
        for w in list(self.windows.values()):   # save open papers first
            w.close(save=True, notify=False)
        ok, msg = updater.apply()
        if not ok:
            self.version_lbl.configure(text="Version " + updater.version(short=True))
            messagebox.showerror("PaperFlow", "The update failed.\n\n" + msg,
                                 parent=self)
            return
        self.destroy()
        updater.restart()

    def make_shortcut(self):
        from . import shortcut
        try:
            made = shortcut.create()
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("PaperFlow", f"Could not create the shortcut:"
                                 f"\n{exc}", parent=self)
            return
        where = "\n".join(str(p) for p in made)
        extra = ("\n\nIt is also in your Applications folder, so you can find "
                 "it with Spotlight or drag it to the Dock." if IS_MAC else "")
        messagebox.showinfo("PaperFlow", "Shortcut created:\n" + where + extra,
                            parent=self)

    def about(self):
        messagebox.showinfo(
            "About PaperFlow",
            f"PaperFlow {updater.version()}\n\nGuided writing of scientific "
            "papers with A. K. Sugiyama's method: logic design, slides, "
            "paper.\n\nProgram folder:\n" + str(updater.APP_DIR) +
            "\n\nYour papers:\n" + str(library_dir()), parent=self)

    # ------------------------------------------------------------- layout
    def _build_menu(self):
        mb = tk.Menu(self)
        if IS_MAC:  # the application menu: "About PaperFlow", Quit (Cmd+Q)
            am = tk.Menu(mb, name="apple", tearoff=0)
            am.add_command(label="About PaperFlow", command=self.about)
            am.add_separator()
            mb.add_cascade(menu=am)
        fm = tk.Menu(mb, tearoff=0)
        fm.add_command(label="New Paper", accelerator=accel("N"),
                       command=self.new_paper)
        fm.add_command(label="Import Paper File…", command=self.import_file)
        fm.add_command(label="Show on iPhone…", command=lambda: self.show_phone())
        from . import offline as OFF
        self._offline_var = tk.BooleanVar(value=OFF.enabled())
        fm.add_checkbutton(label="Keep iPhone Copy in iCloud Drive",
                           variable=self._offline_var,
                           command=self.toggle_offline)
        fm.add_command(label="Show iPhone Copy in Finder",
                       command=self.show_offline)
        fm.add_command(label="Add the Worked Example", command=self.add_example)
        fm.add_separator()
        fm.add_command(label="Change Library Folder…",
                       command=self.change_folder)
        fm.add_command(label="Show Library Folder",
                       command=lambda: reveal(str(library_dir())))
        fm.add_separator()
        if not IS_MAC:  # on a Mac, Quit lives in the application menu
            fm.add_command(label="Quit PaperFlow", command=self.quit_all)
        mb.add_cascade(label="File", menu=fm)
        vm = tk.Menu(mb, tearoff=0)
        vm.add_command(label="Hide or Show Sidebar", accelerator=SIDEBAR_ACCEL,
                       command=lambda: self.responsive.toggle_hidden())
        mb.add_cascade(label="View", menu=vm)
        hm = tk.Menu(mb, tearoff=0)
        hm.add_command(label="Check for Updates\u2026",
                       command=lambda: self.check_updates(manual=True))
        hm.add_command(label="The Method", command=self.show_method)
        hm.add_command(label="Create Desktop Shortcut",
                       command=self.make_shortcut)
        hm.add_separator()
        hm.add_command(label="About PaperFlow", command=self.about)
        mb.add_cascade(label="Help", menu=hm)
        self.win_menu = tk.Menu(mb, tearoff=0, postcommand=self._fill_win_menu)
        mb.add_cascade(label="Window", menu=self.win_menu)
        self.config(menu=mb)

    def _fill_win_menu(self, menu=None, owner=None):
        m = menu or self.win_menu
        owner = owner or self
        m.delete(0, "end")
        m.add_command(label="Close Window", accelerator=accel("W"),
                      command=owner.on_close if owner is self else owner.close)
        m.add_command(label="Minimize", accelerator=accel("M"),
                      command=owner.iconify)
        m.add_separator()
        m.add_command(label="Library", command=self.show_library)
        if self.windows:
            m.add_separator()
            for path, w in self.windows.items():
                m.add_command(label=M.display_title(w.model),
                              command=lambda w=w: self.focus_window(w))

    def _build(self):
        side = tk.Frame(self, bg=COL["side"], width=244)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        sep = tk.Frame(self, bg=COL["separator"], width=1)
        sep.pack(side="left", fill="y")
        brand = tk.Frame(side, bg=COL["side"])
        brand.pack(fill="x", padx=16, pady=(18, 14))
        logo = tk.Canvas(brand, width=34, height=34, bg=COL["side"],
                         highlightthickness=0)
        round_rect(logo, 1, 1, 33, 33, 9, fill=COL["accent"],
                   outline=COL["accent"])
        logo.create_text(17, 17, text="✎", fill="white", font="PF.headline")
        logo.pack(side="left")
        bt = tk.Frame(brand, bg=COL["side"])
        bt.pack(side="left", padx=10)
        tk.Label(bt, text="PaperFlow", bg=COL["side"], fg=COL["text"],
                 font="PF.headline", anchor="w").pack(fill="x")
        tk.Label(bt, text="Library", bg=COL["side"], fg=COL["muted"],
                 font="PF.caption", anchor="w").pack(fill="x")
        tk.Label(side, text="Papers", bg=COL["side"], fg=COL["tertiary"],
                 font="PF.caption_b", anchor="w").pack(fill="x", padx=20,
                                                       pady=(4, 2))
        self.nav = {}
        for key, label, glyph, color in FILTERS:
            it = SidebarItem(side, label, glyph, color,
                             lambda k=key: self.set_filter(k))
            it.pack(fill="x")
            self.nav[key] = it
        tk.Label(side, text="Guide", bg=COL["side"], fg=COL["tertiary"],
                 font="PF.caption_b", anchor="w").pack(fill="x", padx=20,
                                                       pady=(12, 2))
        it = SidebarItem(side, "The Method", "\u2726", "#30B0C7",
                         lambda: self.show_method())
        it.pack(fill="x")
        self.nav["method"] = it
        tk.Frame(side, bg=COL["side"]).pack(fill="both", expand=True)
        tk.Label(side, text="LIBRARY FOLDER", bg=COL["side"],
                 fg=COL["tertiary"], font="PF.caption_b",
                 anchor="w").pack(fill="x", padx=20)
        self.folder_lbl = WrapLabel(side, "", bg=COL["side"], fg=COL["muted"],
                                    font="PF.caption")
        self.folder_lbl.pack(fill="x", padx=20, pady=(2, 6))
        row = tk.Frame(side, bg=COL["side"])
        row.pack(fill="x", padx=14, pady=(0, 6))
        PillButton(row, "Change…", self.change_folder, "plain").pack(side="left")
        PillButton(row, "Show", lambda: reveal(str(library_dir())),
                   "plain").pack(side="left")
        self.version_lbl = tk.Label(side, text="Version " + updater.version(short=True),
                                    bg=COL["side"], fg=COL["tertiary"],
                                    font="PF.caption", anchor="w",
                                    cursor="hand2")
        self.version_lbl.pack(fill="x", padx=20, pady=(0, 14))
        self.version_lbl.bind("<Button-1>",
                              lambda e: self.check_updates(manual=True))

        main = tk.Frame(self, bg=COL["bg"])
        main.pack(side="left", fill="both", expand=True)
        hdr = tk.Frame(main, bg=COL["bg"])
        hdr.pack(fill="x", padx=26, pady=(22, 12))
        txt = tk.Frame(hdr, bg=COL["bg"])
        tk.Label(txt, text="LIBRARY", bg=COL["bg"], fg=COL["tertiary"],
                 font="PF.caption_b", anchor="w").pack(fill="x")
        self.h_title = tk.Label(txt, text="", bg=COL["bg"], fg=COL["text"],
                                font="PF.largetitle", anchor="w")
        self.h_title.pack(fill="x")
        # buttons first, so a narrow window cuts the title, never a button
        PillButton(hdr, "+  New Paper", self.new_paper, "primary").pack(
            side="right", anchor="s")
        PillButton(hdr, "\u25AF  Show on iPhone", self.show_phone).pack(
            side="right", anchor="s", padx=(0, 10))
        self.hdr_caption = txt.winfo_children()[0]
        self.hdr, self._hdr_txt = hdr, txt
        self.search_row = tk.Frame(main, bg=COL["bg"])
        self.search = LineField(main, width=28,
                                placeholder="Search title, journal, value…")
        self.search.pack(in_=hdr, side="right", padx=12, anchor="s")
        txt.pack(side="left", fill="x", expand=True)
        self.search.on_change = lambda v: self._rebuild_cards()

        self.banner_host = tk.Frame(main, bg=COL["bg"])
        self.banner_host.pack(fill="x")
        body = tk.Frame(main, bg=COL["bg"])
        body.pack(fill="both", expand=True)
        self.body, self.main, self.method_view = body, main, None
        self.look_sf = ScrollFrame(body)
        self.look_sf.configure(width=380)
        self.look_sf.pack(side="right", fill="y", padx=(0, 0))
        self.look_sf.pack_propagate(False)
        self.grid_sf = ScrollFrame(body)
        self.grid_sf.pack(side="left", fill="both", expand=True)
        self.grid = tk.Frame(self.grid_sf.inner, bg=COL["bg"])
        self.grid.pack(fill="both", expand=True, padx=(22, 8), pady=(0, 20))
        self.grid.bind("<Configure>", self._reflow)
        body.bind("<Configure>", self._fit_look, add="+")
        self._look_hidden = False
        hidden, remember = remembered_sidebar("library")
        self.responsive = Responsive(self, side, sep, main, breakpoint=900,
                                     on_mode=self._narrow_mode, hidden=hidden,
                                     on_user=remember)
        self.bind(SIDEBAR_KEY, lambda e: (self.responsive.toggle_hidden(),
                                          "break")[1])

    # ------------------------------------------------------------- data
    def refresh(self):
        """Re-read the library folder and redraw."""
        self._refresh_job = None
        self.entries = scan()
        d = str(library_dir())
        home = str(Path.home())
        self.folder_lbl.configure(text="~" + d[len(home):] if d.startswith(home)
                                  else d)
        counts = {k: 0 for k, *_ in FILTERS}
        for e in self.entries:
            counts["all"] += 1
            if "data" in e:
                counts[category(e["data"])] += 1
        for k, it in self.nav.items():
            it.update_state(k == self.filter, badge=counts.get(k) or "")
        if self.filter == "method":
            self._show_method_view()
            return
        self._show_papers_view()
        self.h_title.configure(text=dict((k, l) for k, l, *_ in FILTERS)[self.filter])
        self._rebuild_cards()

    def refresh_soon(self):
        if self._refresh_job:
            self.after_cancel(self._refresh_job)
        self._refresh_job = self.after(800, self.refresh)

    def _visible_entries(self):
        q = self.search.get().strip().lower()
        out = []
        for e in self.entries:
            if "data" in e:
                p = e["data"]
                cat = category(p)
                if self.filter == "all":
                    if cat == "archived":
                        continue
                elif cat != self.filter:
                    continue
                if q:
                    hay = " ".join([M.display_title(p), p["meta"]["journal"],
                                    p["meta"]["authors"],
                                    p["three_point"]["value"],
                                    p["three_point"]["trick"]]).lower()
                    if q not in hay:
                        continue
            elif self.filter not in ("all", "active"):
                continue
            out.append(e)
        out.sort(key=lambda e: -e["mtime"])
        return out

    def _rebuild_cards(self):
        for w in self.grid.winfo_children():
            w.destroy()
        self.cards = {}
        vis = self._visible_entries()
        if not vis:
            self._empty_state()
        for e in vis:
            self.cards[e["path"]] = PaperCard(self.grid, e, self.select,
                                              self.open_paper)
        self._cols = 0
        self._reflow()
        if self.selected not in self.cards:
            self.selected = vis[0]["path"] if vis else None
        self.select(self.selected)

    def _empty_state(self):
        f = tk.Frame(self.grid, bg=COL["bg"])
        f.grid(row=0, column=0, sticky="nsew", pady=60)
        msg = {"all": "No papers yet", "active": "No papers in progress",
               "submitted": "Nothing submitted yet",
               "accepted": "No accepted papers yet",
               "archived": "No archived papers"}[self.filter]
        tk.Label(f, text=msg, bg=COL["bg"], fg=COL["text"],
                 font="PF.title2").pack()
        if self.search.get().strip():
            tk.Label(f, text="No paper matches the search.", bg=COL["bg"],
                     fg=COL["muted"], font="PF.body").pack(pady=6)
            return
        tk.Label(f, text="Every paper you start is kept here, saved "
                 "automatically.", bg=COL["bg"], fg=COL["muted"],
                 font="PF.body").pack(pady=(6, 14))
        if self.filter in ("all", "active"):
            row = tk.Frame(f, bg=COL["bg"])
            row.pack()
            PillButton(row, "+  New Paper", self.new_paper, "primary").pack(
                side="left", padx=4)
            PillButton(row, "Add the Worked Example", self.add_example).pack(
                side="left", padx=4)
            PillButton(row, "Import File…", self.import_file).pack(
                side="left", padx=4)

    def _reflow(self, _e=None):
        if not self.cards:
            self.grid.columnconfigure(0, weight=1)
            return
        w = self.grid.winfo_width()
        cols = max(1, min(4, w // 300)) if w > 1 else 2
        if cols == self._cols:
            return
        self._cols = cols
        for c in range(6):
            self.grid.columnconfigure(c, weight=1 if c < cols else 0,
                                      uniform="c" if c < cols else "")
        for i, card in enumerate(self.cards.values()):
            card.grid(row=i // cols, column=i % cols, sticky="nsew",
                      padx=(0, 14), pady=(0, 14))

    # ------------------------------------------------------------- quick look
    def select(self, path):
        self.selected = path
        for p, c in self.cards.items():
            c.set_selected(p == path)
        self._quick_look()

    def _quick_look(self):
        inner = self.look_sf.inner
        for w in inner.winfo_children():
            w.destroy()
        e = next((x for x in self.entries if x["path"] == self.selected), None)
        if not e:
            return
        box = Rounded(inner, fill=COL["card"], outline=COL["separator"],
                      radius=14, padx=18, pady=16)
        box.pack(fill="x", padx=(8, 22), pady=(0, 20))
        b = box.inner
        if "error" in e:
            WrapLabel(b, e["error"], bg=COL["card"], fg=COL["fail"]).pack(fill="x")
            PillButton(b, "Move to Trash", lambda: self.trash(e["path"]),
                       "normal").pack(anchor="w", pady=10)
            return
        p = e["data"]
        tk.Label(b, text="QUICK LOOK", bg=COL["card"], fg=COL["tertiary"],
                 font="PF.caption_b", anchor="w").pack(fill="x")
        WrapLabel(b, M.display_title(p), bg=COL["card"],
                  font="PF.title2").pack(fill="x", pady=(4, 6))
        fg, bg = status_colors(p)
        row = tk.Frame(b, bg=COL["card"])
        row.pack(fill="x")
        pill(row, "Archived" if p["meta"].get("archived") else
             p["meta"]["status"], fg, bg).pack(side="left")
        tk.Label(row, text=f"  {int(round(overall_progress(p) * 100))}% done",
                 bg=COL["card"], fg=COL["muted"],
                 font="PF.callout").pack(side="left")

        def kv(k, v):
            if not v:
                return
            tk.Label(b, text=k.upper(), bg=COL["card"], fg=COL["tertiary"],
                     font="PF.caption_b", anchor="w").pack(fill="x",
                                                          pady=(12, 0))
            WrapLabel(b, v, bg=COL["card"], font="PF.callout").pack(fill="x")

        m, tp = p["meta"], p["three_point"]
        kv("Journal", m["journal"])
        kv("Authors", m["authors"])
        kv("Value", tp["value"])
        kv("Trick", tp["trick"])
        kv("Problem", tp["problem"])
        abst = M.assembled_abstract(p)
        kv("Abstract", abst[:600] + ("…" if len(abst) > 600 else ""))
        dates = []
        if m.get("deadline"):
            dates.append(f"Target date {m['deadline']}")
        if m.get("submitted_on"):
            dates.append(f"Submitted {m['submitted_on']}")
        dates.append(f"Created {p.get('created', '')[:10]}")
        dates.append(f"Edited {ago(e['mtime'])}")
        kv("Dates", "\n".join(dates))
        kv("File", os.path.basename(e["path"]))

        btns = tk.Frame(b, bg=COL["card"])
        btns.pack(fill="x", pady=(16, 0))
        PillButton(btns, "Open", lambda: self.open_paper(e["path"]),
                   "primary").pack(side="left", padx=(0, 8))
        PillButton(btns, "Duplicate", lambda: self.duplicate(e["path"])).pack(
            side="left")
        btns2 = tk.Frame(b, bg=COL["card"])
        btns2.pack(fill="x", pady=(8, 0))
        arch = p["meta"].get("archived")
        PillButton(btns2, "Unarchive" if arch else "Archive",
                   lambda: self.set_archived(e["path"], not arch)).pack(
            side="left", padx=(0, 8))
        PillButton(btns2, "Show File", lambda: reveal(e["path"])).pack(
            side="left", padx=(0, 8))
        PillButton(btns2, "Trash", lambda: self.trash(e["path"]),
                   "subtle").pack(side="left")

    # ------------------------------------------------------------- actions
    # ------------------------------------------------------------- method
    def show_method(self, chapter=None):
        self.deiconify()
        self.lift()
        self.filter = "method"
        self.refresh()
        if chapter:
            self.after(150, lambda: self.method_view.goto(chapter))

    def _show_method_view(self):
        from .method_guide import MethodView
        self.h_title.configure(text="The Method")
        self.hdr_caption.configure(text="GUIDE")
        self._search_on = False
        self._place_search()
        self.body.pack_forget()
        if self.method_view is None:
            self.method_view = MethodView(self.main, self.open_stage)
        self.method_view.pack(fill="both", expand=True)

    def _show_papers_view(self):
        self.hdr_caption.configure(text="LIBRARY")
        if self.method_view is not None:
            self.method_view.pack_forget()
        if not getattr(self, "_search_on", True):
            self._search_on = True
            self._place_search()
        if not self.body.winfo_ismapped():
            self.body.pack(fill="both", expand=True)

    def open_stage(self, key):
        """'Do it in PaperFlow': open that stage in the paper you are on."""
        w = next(iter(self.windows.values()), None)
        if w is None:
            ents = [e for e in self.entries if "data" in e
                    and category(e["data"]) == "active"]
            if not ents:
                if messagebox.askyesno("PaperFlow", "You have no paper in "
                                       "progress. Start a new paper now?",
                                       parent=self):
                    self.new_paper()
                    w = next(iter(self.windows.values()), None)
                if w is None:
                    return
            else:
                ents.sort(key=lambda e: -e["mtime"])
                self.open_paper(ents[0]["path"])
                w = self.windows.get(ents[0]["path"])
                if w is None:
                    return
        w.show(key)
        self.focus_window(w)

    def _narrow_mode(self, narrow):
        self._place_search()

    def _place_search(self):
        """Search box beside the buttons, or (half screen) on its own row
        under the title; hidden while The Method is shown."""
        narrow = self.responsive.narrow if hasattr(self, "responsive") else False
        self.search.pack_forget()
        self.search_row.pack_forget()
        if not getattr(self, "_search_on", True):
            return
        if narrow:
            self.search_row.pack(fill="x", padx=26, pady=(0, 10),
                                 after=self.hdr)
            self.search.pack(in_=self.search_row, fill="x")
        else:
            kw = {"before": self._hdr_txt} if self._hdr_txt.winfo_manager() else {}
            self.search.pack(in_=self.hdr, side="right", padx=12, anchor="s",
                             **kw)

    def _fit_look(self, e=None):
        """The paper details panel on the right: narrower in a small window,
        and hidden when the paper cards would not fit beside it."""
        w = self.body.winfo_width()
        if w < 10:
            return
        hide = w < 640
        self.look_sf.configure(width=380 if w >= 900 else 300)
        if hide != self._look_hidden:
            self._look_hidden = hide
            if hide:
                self.look_sf.pack_forget()
            elif self.look_sf.winfo_manager() == "" and \
                    self.grid_sf.winfo_manager():
                self.look_sf.pack(side="right", fill="y", before=self.grid_sf)

    def set_filter(self, key):
        self.responsive.hide_overlay()
        self.filter = key
        self.selected = None
        self.refresh()

    def new_paper(self):
        p = M.default_project()
        path = new_paper_path()
        M.save_project(str(path), p)
        self.filter = "active"
        self.selected = str(path)
        self.refresh()
        self.open_paper(str(path))

    def open_paper(self, path):
        if path in self.windows:
            self.focus_window(self.windows[path])
            return
        from .app import ProjectWindow
        try:
            w = ProjectWindow(self, path)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("PaperFlow", f"Could not open the paper:\n{exc}",
                                 parent=self)
            return
        self.windows[path] = w

    def focus_window(self, w):
        w.deiconify()
        w.lift()
        w.focus_force()

    def window_closed(self, w):
        for k, v in list(self.windows.items()):
            if v is w:
                del self.windows[k]
        self.refresh()
        if self.state() == "withdrawn" and not self.windows:
            self.show_library()

    def show_library(self):
        self.deiconify()
        self.lift()
        self.focus_force()
        self.refresh()

    def _modify(self, path, fn):
        """Change a paper whether or not it is open in a window."""
        if path in self.windows:
            w = self.windows[path]
            fn(w.model)
            w.changed()
            w.save()
            w.refresh_current()
        else:
            p = M.load_project(path)
            fn(p)
            M.save_project(path, p)
        self.refresh()

    # ------------------------------------------------------------- iPhone
    def run_from_thread(self, fn, timeout=20):
        """Run fn() on the app's own thread and return its result. Called
        by the iPhone server, whose requests run in other threads (Tk must
        only be touched from its own thread)."""
        done, box = threading.Event(), {}
        self._ui_q.put((fn, done, box))
        if not done.wait(timeout):
            box["cancelled"] = True
            raise TimeoutError("PaperFlow on the computer is busy (a dialog "
                               "may be open). Nothing was changed; try again.")
        if "error" in box:
            raise box["error"]
        return box.get("value")

    def _poll_phone_changes(self):
        try:
            while True:
                fn, done, box = self._ui_q.get_nowait()
                if box.get("cancelled"):
                    continue
                try:
                    box["value"] = fn()
                except Exception as exc:  # noqa: BLE001
                    box["error"] = exc
                done.set()
        except queue.Empty:
            pass
        try:
            self.after(120, self._poll_phone_changes)
        except tk.TclError:
            pass

    def _window_for(self, path):
        if path in self.windows:
            return self.windows[path]
        real = os.path.realpath(path)
        for k, w in self.windows.items():
            if os.path.realpath(k) == real:
                return w
        return None

    def phone_edit(self, path, fn):
        """Apply a change made on the iPhone (on the app's thread). If the
        paper is open, change the window's own copy, save it and show the
        change, so the window can never save an older version over it."""
        w = self._window_for(path)
        if w is not None:
            res = fn(w.model)
            if res.get("changed"):
                w.changed()
                w.save()
                w.reload_pages()
                w.status("Changed on the iPhone and saved.")
        else:
            p = M.load_project(path)
            res = fn(p)
            if res.get("changed"):
                M.save_project(path, p)
        if res.get("changed"):
            self.refresh_soon()
        return res

    def set_archived(self, path, on):
        self._modify(path, lambda p: p["meta"].__setitem__("archived", on))

    def duplicate(self, path):
        try:
            p = M.load_project(path)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("PaperFlow", str(exc), parent=self)
            return
        p["id"] = M.new_id()
        p["created"] = M._now()
        p["meta"]["working_title"] = (M.display_title(p) + " (copy)")
        for k in ("F", "G"):
            if p["title"].get(k):
                p["title"][k] += " (copy)" if k == p["title"].get("chosen") else ""
        p["meta"].update(status="Logic design", submitted_on="", archived=False)
        new = new_paper_path(M.display_title(p))
        M.save_project(str(new), p)
        self.filter = "active"
        self.selected = str(new)
        self.refresh()

    def trash(self, path):
        name = os.path.basename(path)
        if not messagebox.askyesno(
                "Move to Trash", f"Move '{name}' to the library's .Trash "
                "folder? You can restore it from there.", parent=self):
            return
        if path in self.windows:
            self.windows[path].close(save=True)
        dest = library_dir() / ".Trash"
        dest.mkdir(exist_ok=True)
        target = dest / name
        if target.exists():
            target = dest / f"{target.stem}-{M.new_id()}{target.suffix}"
        shutil.move(path, target)
        self.selected = None
        self.refresh()

    def import_file(self):
        path = filedialog.askopenfilename(
            parent=self, filetypes=[("PaperFlow paper", "*.paper.json"),
                                    ("JSON", "*.json")])
        if not path:
            return
        try:
            p = M.load_project(path)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("PaperFlow", f"Not a PaperFlow file:\n{exc}",
                                 parent=self)
            return
        if Path(path).resolve().parent == library_dir().resolve():
            self.selected = path
            self.refresh()
            return
        new = new_paper_path(M.display_title(p))
        M.save_project(str(new), p)
        self.filter = "all" if not p["meta"].get("archived") else "archived"
        self.selected = str(new)
        self.refresh()

    def add_example(self):
        if not EXAMPLE.exists():
            messagebox.showerror("PaperFlow", "The example file is missing.",
                                 parent=self)
            return
        p = M.load_project(str(EXAMPLE))
        new = new_paper_path("example-blue-led")
        M.save_project(str(new), p)
        self.filter = "active"
        self.selected = str(new)
        self.refresh()

    def change_folder(self):
        d = filedialog.askdirectory(parent=self, initialdir=str(library_dir()),
                                    title="Choose the folder for your papers")
        if not d:
            return
        if self.windows:
            messagebox.showinfo("PaperFlow", "Close all open papers first.",
                                parent=self)
            return
        set_library_dir(d)
        self.selected = None
        self.refresh()
        messagebox.showinfo("PaperFlow", "Library folder changed. Papers in "
                            "the old folder stay there; move their "
                            ".paper.json files here if you want them listed.",
                            parent=self)

    def on_close(self):
        if self.windows:
            self.withdraw()      # keep running while papers are open
        else:
            self.quit_all()

    def quit_all(self):
        if getattr(self, "_quitting", False):
            return
        self._quitting = True
        try:
            self.phone.stop()
        except Exception:  # noqa: BLE001
            pass
        for w in list(self.windows.values()):
            try:
                w.close(save=True, notify=False)
            except tk.TclError:
                pass
        try:   # leave the iPhone copy up to date for when the Mac is off
            from . import offline as OFF
            if OFF.enabled():
                OFF.write()
        except Exception:  # noqa: BLE001
            pass
        try:
            self.destroy()
        except tk.TclError:
            pass

    def toggle_offline(self):
        from . import offline as OFF
        on = bool(self._offline_var.get())
        if on and OFF.target_dir() is None:
            self._offline_var.set(False)
            messagebox.showinfo(
                "iCloud Drive is off",
                "Turn on iCloud Drive on this Mac (System Settings > your "
                "name > iCloud > iCloud Drive), then try again.", parent=self)
            return
        OFF.set_enabled(on)
        if on:
            self.offline.run()

    def show_offline(self):
        from . import offline as OFF
        d = OFF.target_dir()
        if d is None:
            messagebox.showinfo(
                "iCloud Drive is off",
                "Turn on iCloud Drive on this Mac (System Settings > your "
                "name > iCloud > iCloud Drive) to keep an iPhone copy.",
                parent=self)
            return
        self.offline.run(wait=True)
        reveal(str(d))

    def show_phone(self):
        from .phone import PhoneDialog
        if self._phone_dialog is not None and self._phone_dialog.winfo_exists():
            self._phone_dialog.lift()
            return
        self._phone_dialog = PhoneDialog(self, self.phone)

    def reopen(self):
        """Dock icon clicked (or app re-opened) with no window visible."""
        if self.state() == "withdrawn" or not self.windows:
            self.show_library()


# ==========================================================================
# paper chooser (used to import things from another paper)
# ==========================================================================
def choose_paper(parent, exclude: str | None = None, title="Choose a paper"):
    entries = [e for e in scan() if "data" in e and e["path"] != exclude]
    if not entries:
        messagebox.showinfo("PaperFlow", "There are no other papers in the "
                            "library.", parent=parent)
        return None
    top = tk.Toplevel(parent)
    top.title(title)
    top.configure(bg=COL["bg"])
    top.transient(parent)
    top.geometry("460x420")
    tk.Label(top, text=title, bg=COL["bg"], fg=COL["text"],
             font="PF.title3").pack(fill="x", padx=18, pady=(16, 8))
    from .widgets import make_list
    box, lb = make_list(top, height=12)
    box.pack(fill="both", expand=True, padx=18)
    entries.sort(key=lambda e: -e["mtime"])
    for e in entries:
        lb.insert("end", M.display_title(e["data"]))
    result = {"path": None}

    def ok(_e=None):
        sel = lb.curselection()
        if sel:
            result["path"] = entries[sel[0]]["path"]
        top.destroy()
    lb.bind("<Double-Button-1>", ok)
    row = tk.Frame(top, bg=COL["bg"])
    row.pack(fill="x", padx=18, pady=14)
    PillButton(row, "Choose", ok, "primary").pack(side="right")
    PillButton(row, "Cancel", top.destroy).pack(side="right", padx=8)
    top.grab_set()
    parent.wait_window(top)
    return result["path"]
