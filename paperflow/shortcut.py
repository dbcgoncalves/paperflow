"""Create a desktop shortcut that starts PaperFlow with a double-click.

macOS: a small ``PaperFlow.app`` (with the PaperFlow icon) on the Desktop
and in ~/Applications, so it also shows up in Launchpad and Spotlight.
Windows: a ``PaperFlow.lnk`` on the Desktop. Linux: a ``.desktop`` file.

The shortcut only points at this program folder, so it keeps working
after every update.
"""
from __future__ import annotations

import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

from . import __version__

APP_DIR = Path(__file__).resolve().parent.parent
ASSETS = Path(__file__).resolve().parent / "assets"
RUN = APP_DIR / "run_paperflow.py"


def _python() -> str:
    """The Python running PaperFlow now (the one known to work)."""
    exe = Path(sys.executable)
    if sys.platform.startswith("win"):  # pythonw.exe avoids a console window
        w = exe.with_name("pythonw.exe")
        if w.exists():
            return str(w)
    return str(exe)


def _mac_app(dest: Path) -> Path:
    app = dest / "PaperFlow.app"
    if app.exists():
        shutil.rmtree(app)
    (app / "Contents" / "MacOS").mkdir(parents=True)
    (app / "Contents" / "Resources").mkdir(parents=True)
    shutil.copy2(ASSETS / "PaperFlow.icns",
                 app / "Contents" / "Resources" / "PaperFlow.icns")
    with open(app / "Contents" / "Info.plist", "wb") as fh:
        plistlib.dump({
            "CFBundleName": "PaperFlow",
            "CFBundleDisplayName": "PaperFlow",
            "CFBundleIdentifier": "com.dbcgoncalves.paperflow",
            "CFBundleVersion": __version__,
            "CFBundleShortVersionString": __version__,
            "CFBundlePackageType": "APPL",
            "CFBundleExecutable": "PaperFlow",
            "CFBundleIconFile": "PaperFlow",
            "LSMinimumSystemVersion": "11.0",
            "NSHighResolutionCapable": True,
        }, fh)
    launcher = app / "Contents" / "MacOS" / "PaperFlow"
    launcher.write_text(
        "#!/bin/bash\n"
        "# Starts PaperFlow from its program folder (kept up to date by git).\n"
        f'cd "{APP_DIR}"\n'
        f'PY="{_python()}"\n'
        '[ -x "$PY" ] || PY="$(command -v python3.15 || command -v python3)"\n'
        f'exec "$PY" "{RUN}" "$@"\n', encoding="utf-8")
    launcher.chmod(0o755)
    subprocess.run(["touch", str(app)], check=False)  # refresh Finder's icon
    return app


def _windows_lnk(desktop: Path) -> Path:
    lnk = desktop / "PaperFlow.lnk"
    ps = (
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}');"
        "$s.TargetPath='{py}';$s.Arguments='\"{run}\"';"
        "$s.WorkingDirectory='{wd}';$s.IconLocation='{ico}';$s.Save()"
    ).format(lnk=lnk, py=_python(), run=RUN, wd=APP_DIR,
             ico=ASSETS / "PaperFlow.ico")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True,
                   capture_output=True)
    return lnk


def _linux_desktop(desktop: Path) -> Path:
    f = desktop / "paperflow.desktop"
    f.write_text("[Desktop Entry]\nType=Application\nName=PaperFlow\n"
                 f"Exec=\"{_python()}\" \"{RUN}\"\nPath={APP_DIR}\n"
                 f"Icon={ASSETS / 'icon.png'}\nTerminal=false\n"
                 "Categories=Office;Education;\n", encoding="utf-8")
    f.chmod(0o755)
    return f


def create() -> list[Path]:
    """Create the shortcut(s); returns what was created."""
    home = Path.home()
    desktop = home / "Desktop"
    desktop.mkdir(exist_ok=True)
    if sys.platform == "darwin":
        made = [_mac_app(desktop)]
        apps = home / "Applications"
        apps.mkdir(exist_ok=True)
        made.append(_mac_app(apps))
        return made
    if sys.platform.startswith("win"):
        return [_windows_lnk(desktop)]
    return [_linux_desktop(desktop)]


if __name__ == "__main__":
    for p in create():
        print("Created", p)
