"""messagebox wrappers that attach each dialog to the window in focus, so
it appears over the paper you are working on (several can be open)."""
import tkinter as tk
from tkinter import messagebox as _mb


def _with_parent(kw):
    if "parent" not in kw:
        root = getattr(tk, "_default_root", None)
        try:
            w = root.focus_get() if root else None
            if w is not None:
                kw["parent"] = w.winfo_toplevel()
        except (tk.TclError, KeyError):
            pass
    return kw


def showinfo(title=None, message=None, **kw):
    return _mb.showinfo(title, message, **_with_parent(kw))


def showerror(title=None, message=None, **kw):
    return _mb.showerror(title, message, **_with_parent(kw))


def showwarning(title=None, message=None, **kw):
    return _mb.showwarning(title, message, **_with_parent(kw))


def askyesno(title=None, message=None, **kw):
    return _mb.askyesno(title, message, **_with_parent(kw))


def askyesnocancel(title=None, message=None, **kw):
    return _mb.askyesnocancel(title, message, **_with_parent(kw))


def askokcancel(title=None, message=None, **kw):
    return _mb.askokcancel(title, message, **_with_parent(kw))
