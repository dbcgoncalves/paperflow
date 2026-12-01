"""Self-update from GitHub when the app opens (shared module: identical in
every program; the app identity comes from the package __init__).

Works when the program was installed with ``git clone``: on start-up the
app calls ``check_async``, which runs ``git fetch`` in a background thread;
if GitHub is ahead it shows an "Update and Restart" banner that calls
``apply()`` (``git pull --ff-only``) and then ``restart()``. User data must
live outside the program folder, so an update never touches it.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from . import ENTRY, __version__

APP_DIR = Path(__file__).resolve().parent.parent
_ENV = dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C")


def _git(*args, timeout=20) -> tuple[int, str]:
    try:
        r = subprocess.run(["git", "-C", str(APP_DIR), *args],
                           capture_output=True, text=True, timeout=timeout,
                           env=_ENV)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)


def is_git_install() -> bool:
    return shutil.which("git") is not None and (APP_DIR / ".git").exists()


def version(short: bool = False) -> str:
    """Human-readable version: '1.2.0 (abc1234, 2026-12-01)'."""
    if not is_git_install():
        return __version__
    code, out = _git("log", "-1", "--format=%h" if short else "--format=%h, %cs")
    return f"{__version__} ({out})" if code == 0 and out else __version__


def check() -> dict:
    """Fetch and compare with GitHub. Blocking; call from a thread."""
    if not is_git_install():
        return {"state": "not_git"}
    code, out = _git("fetch", "--quiet", "origin")
    if code != 0:
        return {"state": "offline", "detail": out}
    code, out = _git("rev-list", "--count", "HEAD..@{u}")
    if code != 0:
        return {"state": "error", "detail": out}
    behind = int(out or 0)
    if not behind:
        return {"state": "current"}
    _, log = _git("log", "--format=%s", "HEAD..@{u}")
    return {"state": "available", "count": behind,
            "changes": [l for l in log.splitlines() if l.strip()][:8]}


def check_async(root, callback) -> None:
    """Run check() in a thread and deliver the result on the Tk thread."""
    def work():
        res = check()
        try:
            root.after(0, lambda: callback(res))
        except RuntimeError:  # window closed meanwhile
            pass
    threading.Thread(target=work, daemon=True).start()


def apply() -> tuple[bool, str]:
    """Pull the new version. Refuses if program files were edited locally."""
    code, out = _git("status", "--porcelain", "--untracked-files=no")
    if code != 0:
        return False, out
    if out.strip():
        return False, ("Some program files were changed on this computer, so "
                       "the update was not applied:\n\n" + out +
                       "\n\nRun 'git -C \"" + str(APP_DIR) + "\" stash' to "
                       "set them aside, then update again.")
    req = APP_DIR / "requirements-optional.txt"
    before = req.read_text() if req.exists() else ""
    code, out = _git("pull", "--ff-only", "--quiet", timeout=60)
    if code != 0:
        return False, out
    if (req.read_text() if req.exists() else "") != before:
        _install_requirements()
    return True, ""


def _install_requirements() -> None:
    """Install new optional dependencies, if the update added any."""
    req = APP_DIR / "requirements-optional.txt"
    if req.exists():
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet",
                        "-r", str(req)], capture_output=True, timeout=180,
                       check=False)


def restart() -> None:
    """Start the updated program in place of this one."""
    script = APP_DIR / ENTRY
    os.execv(sys.executable, [sys.executable, str(script)])
