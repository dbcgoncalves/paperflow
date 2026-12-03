"""View the app on an iPhone (shared module: identical in every program).

The app serves a small web page to devices that can reach this computer:
the same Wi-Fi, or anywhere through Tailscale. The iPhone opens it in
Safari (scan the QR code) and "Add to Home Screen" turns it into an app
icon. The page is view only unless the program's provider opts in to
changes (see ``post`` below); even then the user can switch changes off.

Each program supplies a *provider* with four methods:
    pages()            -> [(slug, label), ...]   tabs on the home screen
    render(path, query)-> (title, html)           "" is the home page
    file(key)          -> absolute path or None   images and figure files
    stamp()            -> str                     changes when data changes
and, only if the phone may change data, a fifth one:
    post(path, form)   -> ("redirect", url)       after a saved change
                        | (title, html)           a page to show instead
The server sets ``provider.editing`` (True/False) before every request, so
pages can show or hide their edit controls. Programs that control
instruments (Bancada) must never define ``post``.

Privacy: every address carries a long random key (kept in
~/.<APP_ID>/phone.json) and anything without it gets a 404. "New private
link" replaces the key and cuts off every phone that had the old one.
"""
from __future__ import annotations

import html
import json
import mimetypes
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import APP_ID, APP_NAME
from .widgets import COL, PillButton, Rounded, WrapLabel, RadioField, CheckField

ASSETS = Path(__file__).resolve().parent / "assets"
SETTINGS = Path.home() / f".{APP_ID}" / "phone.json"
DEFAULT_PORT = 8765
MAX_POST = 2_000_000          # bytes; a whole manuscript section fits easily


# --------------------------------------------------------------------------
# settings and addresses
# --------------------------------------------------------------------------
def load() -> dict:
    try:
        s = json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        s = {}
    s.setdefault("token", secrets.token_urlsafe(18))
    s.setdefault("port", DEFAULT_PORT)
    s.setdefault("autostart", False)
    s.setdefault("allow_edit", True)
    return s


def save(s: dict) -> None:
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(s, indent=2), encoding="utf-8")


def _is_tailscale(ip: str) -> bool:
    try:
        a, b = (int(x) for x in ip.split(".")[:2])
    except ValueError:
        return False
    return a == 100 and 64 <= b <= 127        # 100.64.0.0/10


def _tailscale_ips() -> list[str]:
    """This computer's Tailscale address(es), if Tailscale is connected.

    The Wi-Fi lookups below rarely see it on a Mac (Tailscale sits on a
    separate utun interface), so ask the Tailscale app, then the system's
    interface list."""
    found = []
    for cmd in (["tailscale", "ip", "-4"],
                ["/Applications/Tailscale.app/Contents/MacOS/Tailscale",
                 "ip", "-4"]):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if r.returncode == 0:
            found += [l.strip() for l in r.stdout.splitlines()
                      if _is_tailscale(l.strip())]
            if found:
                return found
    for cmd in (["ifconfig"], ["ip", "-4", "-o", "addr"]):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
        except (OSError, subprocess.TimeoutExpired):
            continue
        for tok in r.stdout.replace("/", " ").split():
            if tok.count(".") == 3 and _is_tailscale(tok):
                found.append(tok)
        if found:
            break
    return found


def addresses() -> list[tuple[str, str]]:
    """(label, host) pairs at which the iPhone may reach this computer.

    Tailscale comes first when it is connected: its link works on the same
    Wi-Fi and from anywhere, so the QR code and a Home Screen icon made from
    it keep working away from the lab."""
    out, seen = [], set()

    def add(label, host):
        if host and host not in seen:
            seen.add(host)
            out.append((label, host))
    for ip in _tailscale_ips():
        add("Tailscale (anywhere)", ip)
    if sys.platform == "darwin":  # Bonjour name: survives IP changes
        try:
            r = subprocess.run(["scutil", "--get", "LocalHostName"],
                               capture_output=True, text=True, timeout=3)
            if r.returncode == 0 and r.stdout.strip():
                add("Wi-Fi (name)", r.stdout.strip() + ".local")
        except (OSError, subprocess.TimeoutExpired):
            pass
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))      # no packet is sent
        ips.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None,
                                       socket.AF_INET):
            ips.append(info[4][0])
    except OSError:
        pass
    for ip in ips:
        if ip.startswith("127."):
            continue
        if _is_tailscale(ip):
            add("Tailscale (anywhere)", ip)
        else:
            add("Wi-Fi (address)", ip)
    return out


# --------------------------------------------------------------------------
# page shell: iOS look, dark mode, live refresh
# --------------------------------------------------------------------------
CSS = """
:root{--bg:#F2F2F7;--card:#FFF;--text:#1C1C1E;--muted:#6E6E73;--sep:#E5E5EA;
--blue:#007AFF;--green:#34C759;--orange:#FF9500;--red:#FF3B30;--fill:#E9E9EE}
@media (prefers-color-scheme:dark){:root{--bg:#000;--card:#1C1C1E;
--text:#F2F2F7;--muted:#98989F;--sep:#38383A;--blue:#0A84FF;--fill:#2C2C2E}}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{margin:0;background:var(--bg);color:var(--text);
font:17px/1.4 -apple-system,BlinkMacSystemFont,"SF Pro Text",Helvetica,Arial,sans-serif;
padding:env(safe-area-inset-top) 0 calc(env(safe-area-inset-bottom) + 24px)}
a{color:var(--blue);text-decoration:none}
.top{position:sticky;top:0;z-index:5;background:color-mix(in srgb,var(--bg) 85%,transparent);
-webkit-backdrop-filter:blur(20px);backdrop-filter:blur(20px);padding:10px 16px 6px}
.back{font-size:17px;display:inline-block;min-height:24px}
h1{font-size:32px;line-height:1.15;margin:6px 16px 12px;font-weight:700;letter-spacing:-.4px}
h2{font-size:13px;font-weight:600;text-transform:uppercase;color:var(--muted);
margin:22px 32px 6px;letter-spacing:.2px}
.group{background:var(--card);border-radius:12px;margin:0 16px;overflow:hidden}
.row{display:flex;align-items:center;gap:12px;padding:12px 16px;border-top:1px solid var(--sep);color:var(--text)}
.row:first-child{border-top:none}
.row .grow{flex:1;min-width:0}
.row .sub{color:var(--muted);font-size:14px}
.chev{color:#C7C7CC;font-size:20px}
.pill{display:inline-block;font-size:12px;font-weight:600;padding:3px 9px;border-radius:99px}
.card{background:var(--card);border-radius:12px;margin:0 16px;padding:14px 16px}
.muted{color:var(--muted)}.small{font-size:14px}
.seg{display:flex;gap:2px;background:var(--fill);border-radius:9px;padding:2px;margin:4px 16px 4px;overflow-x:auto}
.seg a{flex:1;text-align:center;padding:6px 2px;border-radius:7px;color:var(--text);font-size:13px;white-space:nowrap}
.seg a.on{background:var(--card);font-weight:600;box-shadow:0 1px 3px rgba(0,0,0,.12)}
.bar{height:6px;border-radius:3px;background:var(--fill);overflow:hidden;margin-top:6px}
.bar>i{display:block;height:100%;background:var(--blue);border-radius:3px}
.foot{text-align:center;color:var(--muted);font-size:12px;margin:26px 16px}
img,svg{max-width:100%}
.paper{background:#fff;color:#111;border-radius:12px;margin:0 16px;padding:22px 18px;
font:15px/1.5 Arial,Helvetica,sans-serif}
.paper h3{text-align:center;font-size:20px;margin:0 0 6px}
.paper .au{text-align:center}.paper .af{text-align:center;font-style:italic;font-size:13px;margin-bottom:14px}
.paper .abs{margin:0 6px 14px;font-size:14px}
.paper h4{font-size:14px;margin:18px 0 6px;letter-spacing:.3px}
.paper p{margin:0 0 8px;text-indent:1.2em}
.paper figure{margin:14px 0;text-align:center}.paper figcaption{font-size:13px;text-align:left}
.paper .eq{text-align:center;margin:10px 0;white-space:nowrap;overflow-x:auto}
.paper .bad{color:#D70015;font-weight:600}.paper .refs{font-size:13px}
.ph{background:#F2F2F5;color:#6E6E73;border-radius:8px;padding:18px;font-style:italic}
form{margin:0}
button.row{width:100%;background:none;border:none;font:inherit;text-align:left;cursor:pointer}
.edit-link{font-size:15px;font-weight:400}
.field{margin:0 16px}
.field textarea,.field input[type=text],.field input[type=date]{width:100%;display:block;
font:17px/1.45 -apple-system,BlinkMacSystemFont,"SF Pro Text",Helvetica,Arial,sans-serif;
color:var(--text);background:var(--card);border:1px solid var(--sep);border-radius:12px;
padding:12px 14px;-webkit-appearance:none;appearance:none}
.field textarea{min-height:140px;resize:vertical}
.field textarea.long{min-height:55vh}
.field textarea:focus,.field input:focus{outline:none;border-color:var(--blue)}
.hint{color:var(--muted);font-size:13px;margin:6px 20px 0}
.btns{display:flex;gap:10px;margin:16px 16px 0}
.btn{flex:1;display:block;text-align:center;font:600 17px -apple-system,Helvetica,Arial,sans-serif;
padding:13px 10px;border-radius:12px;border:none;background:var(--fill);color:var(--blue);cursor:pointer}
.btn.primary{background:var(--blue);color:#fff}
.btn.danger{color:var(--red)}
.opts{display:flex;flex-wrap:wrap;gap:8px;margin:0 16px}
.opts button{font:15px -apple-system,Helvetica,Arial,sans-serif;padding:8px 14px;border-radius:99px;
border:1px solid var(--sep);background:var(--card);color:var(--text);cursor:pointer}
.opts button.on{background:var(--blue);border-color:var(--blue);color:#fff;font-weight:600}
.notice{background:color-mix(in srgb,var(--orange) 16%,var(--card));border-radius:12px;
margin:0 16px 4px;padding:12px 14px;font-size:15px}
.mine{white-space:pre-wrap}
"""

JS = """
(function(){var k='scroll:'+location.pathname+location.search;
var y=sessionStorage.getItem(k);if(y)window.scrollTo(0,+y);
addEventListener('scroll',function(){sessionStorage.setItem(k,scrollY)});
var stamp=document.body.dataset.stamp;
var editing=!!document.querySelector('form.edit');
document.querySelectorAll('textarea').forEach(function(t){
function fit(){t.style.height='auto';t.style.height=(t.scrollHeight+4)+'px'}
t.addEventListener('input',fit);fit();
var c=document.querySelector('[data-count]');if(c&&t.dataset.limit){var lim=+t.dataset.limit;
var upd=function(){var n=t.value.trim().length;c.textContent=n;c.style.color=n>lim?'var(--red)':''};
t.addEventListener('input',upd);upd();}});
document.querySelectorAll('form[data-confirm]').forEach(function(f){
f.addEventListener('submit',function(e){if(!confirm(f.dataset.confirm))e.preventDefault()})});
document.querySelectorAll('form').forEach(function(f){f.addEventListener('submit',function(){
f.querySelectorAll('button').forEach(function(b){setTimeout(function(){b.disabled=true},0)})})});
setInterval(function(){if(editing)return;
fetch('STAMP',{cache:'no-store'}).then(function(r){return r.text()})
.then(function(s){if(s&&s!==stamp)location.reload()}).catch(function(){})},4000);})();
"""


def page(base: str, title: str, body: str, stamp: str, back: bool,
         extra_head: str = "", editable: bool = False) -> str:
    t = html.escape(title)
    nav = (f'<div class="top"><a class="back" href="javascript:history.back()">'
           f'‹ Back</a></div>' if back else '<div class="top"></div>')
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="{html.escape(APP_NAME)}">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<link rel="apple-touch-icon" href="{base}asset/icon.png">
<link rel="manifest" href="{base}asset/manifest.json">
<title>{t}</title><style>{CSS}</style>{extra_head}</head>
<body data-stamp="{html.escape(stamp)}">{nav}<h1>{t}</h1>{body}
<div class="foot">{html.escape(APP_NAME)} on your computer, {
"changes are saved there" if editable else "view only"}.
Updated {time.strftime('%H:%M')}</div>
<script>{JS.replace('STAMP', base + 'stamp')}</script></body></html>"""


# --------------------------------------------------------------------------
# server
# --------------------------------------------------------------------------
class PhoneServer:
    def __init__(self, provider):
        self.provider = provider
        self.settings = load()
        self.httpd = None
        self.thread = None
        self.error = ""

    @property
    def running(self) -> bool:
        return self.httpd is not None

    @property
    def can_edit(self) -> bool:
        """The phone may change data: the program allows it (its provider
        has ``post``) and the user has not switched it off."""
        return (callable(getattr(self.provider, "post", None))
                and bool(self.settings.get("allow_edit", True)))

    @property
    def base_path(self) -> str:
        return f"/t/{self.settings['token']}/"

    def urls(self) -> list[tuple[str, str]]:
        port = self.settings["port"]
        return [(label, f"http://{host}:{port}{self.base_path}")
                for label, host in addresses()]

    def start(self) -> bool:
        if self.running:
            return True
        handler = self._handler()
        for port in [self.settings["port"]] + list(range(8766, 8790)):
            try:
                self.httpd = ThreadingHTTPServer(("0.0.0.0", port), handler)
                break
            except OSError:
                self.httpd = None
        if self.httpd is None:
            self.error = "No free network port (8765 to 8789)."
            return False
        self.httpd.daemon_threads = True
        if self.httpd.server_address[1] != self.settings["port"]:
            self.settings["port"] = self.httpd.server_address[1]
            save(self.settings)
        self.thread = threading.Thread(target=self.httpd.serve_forever,
                                       daemon=True)
        self.thread.start()
        self.error = ""
        return True

    def stop(self):
        if self.httpd is not None:
            httpd, self.httpd = self.httpd, None
            threading.Thread(target=lambda: (httpd.shutdown(),
                                             httpd.server_close()),
                             daemon=True).start()

    def new_token(self):
        self.settings["token"] = secrets.token_urlsafe(18)
        save(self.settings)

    # ------------------------------------------------------------ handler
    def _handler(self):
        server = self

        class Handler(BaseHTTPRequestHandler):
            server_version = APP_NAME
            sys_version = ""

            def log_message(self, *a):  # keep the terminal quiet
                pass

            def _send(self, code, body: bytes, ctype="text/html; charset=utf-8",
                      cache="no-store"):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", cache)
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)

            def do_HEAD(self):
                self.do_GET()

            def do_GET(self):
                try:
                    self._route()
                except Exception as exc:  # noqa: BLE001
                    self._send(500, f"<h1>Error</h1><p>{html.escape(str(exc))}"
                               "</p>".encode())

            def do_POST(self):
                try:
                    self._post()
                except Exception as exc:  # noqa: BLE001
                    self._send(500, f"<h1>Error</h1><p>{html.escape(str(exc))}"
                               "</p>".encode())

            def do_PUT(self):           # never accepted
                self._send(405, b"Not allowed")

            do_DELETE = do_PATCH = do_PUT

            def _post(self):
                """A change sent by a form on the phone. Only with the
                private key, only if the program and the user allow
                changes, only a form from this same page (Origin)."""
                u = urllib.parse.urlsplit(self.path)
                base = server.base_path
                if not u.path.startswith(base):
                    self._send(404, b"Not found")
                    return
                if not server.can_edit:
                    self._send(405, b"View only")
                    return
                origin = self.headers.get("Origin")
                if origin and origin != "null":
                    o = urllib.parse.urlsplit(origin).netloc.lower()
                    if o != (self.headers.get("Host") or "").lower():
                        self._send(403, b"Forbidden")
                        return
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    n = -1
                if n < 0 or n > MAX_POST:
                    self._send(413, b"Too large")
                    return
                ctype = (self.headers.get("Content-Type") or "").split(";")[0]
                if ctype.strip().lower() != "application/x-www-form-urlencoded":
                    self._send(415, b"Unsupported form")
                    return
                raw = self.rfile.read(n).decode("utf-8", "replace")
                form = {k: v.replace("\r\n", "\n").replace("\r", "\n")
                        for k, v in urllib.parse.parse_qsl(
                            raw, keep_blank_values=True)}
                rest = urllib.parse.unquote(u.path[len(base):]).strip("/")
                prov = server.provider
                prov.editing = True
                res = prov.post(rest, form)
                if res and res[0] == "redirect":
                    self.send_response(303)
                    self.send_header("Location", base + res[1].lstrip("/"))
                    self.send_header("Content-Length", "0")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
                title, body = res[0], res[1]
                code = res[2] if len(res) > 2 else 200
                doc = page(base, title, body, prov.stamp(), back=True,
                           editable=True)
                self._send(code, doc.encode("utf-8"))

            def _route(self):
                u = urllib.parse.urlsplit(self.path)
                base = server.base_path
                if not u.path.startswith(base):
                    self._send(404, b"Not found")
                    return
                rest = urllib.parse.unquote(u.path[len(base):])
                q = dict(urllib.parse.parse_qsl(u.query))
                prov = server.provider
                if rest == "stamp":
                    self._send(200, prov.stamp().encode(), "text/plain")
                elif rest == "asset/icon.png":
                    self._send(200, (ASSETS / "icon.png").read_bytes(),
                               "image/png", "max-age=86400")
                elif rest == "asset/manifest.json":
                    m = {"name": APP_NAME, "short_name": APP_NAME,
                         "start_url": base, "display": "standalone",
                         "background_color": "#F2F2F7",
                         "icons": [{"src": base + "asset/icon.png",
                                    "sizes": "512x512", "type": "image/png"}]}
                    self._send(200, json.dumps(m).encode(),
                               "application/manifest+json")
                elif rest.startswith("file/"):
                    path = prov.file(rest[5:])
                    if not path or not os.path.isfile(path):
                        self._send(404, b"Not found")
                        return
                    ctype = mimetypes.guess_type(path)[0] or \
                        "application/octet-stream"
                    with open(path, "rb") as fh:
                        self._send(200, fh.read(), ctype, "max-age=60")
                else:
                    prov.editing = server.can_edit
                    title, body = prov.render(rest.strip("/"), q)
                    extra = getattr(prov, "head", lambda p, q: "")(rest, q)
                    doc = page(base, title, body, prov.stamp(),
                               back=bool(rest.strip("/")), extra_head=extra,
                               editable=server.can_edit)
                    self._send(200, doc.encode("utf-8"))
        return Handler


# --------------------------------------------------------------------------
# "Show on iPhone" window
# --------------------------------------------------------------------------
class PhoneDialog(tk.Toplevel):
    def __init__(self, parent, server: PhoneServer):
        super().__init__(parent)
        self.server = server
        self.title(f"Show {APP_NAME} on iPhone")
        self.configure(bg=COL["bg"])
        self.geometry("560x760")
        self.resizable(False, True)
        top = tk.Frame(self, bg=COL["bg"])
        top.pack(fill="x", padx=22, pady=(18, 8))
        tk.Label(top, text="Show on iPhone", bg=COL["bg"], fg=COL["text"],
                 font="PF.title2", anchor="w").pack(side="left")
        self.mode = RadioField(top, "", [("on", "On"), ("off", "Off")])
        self.mode.pack(side="right")
        self.mode.on_change = self._toggle
        editable = callable(getattr(server.provider, "post", None))
        WrapLabel(self, ("A page of your data that the iPhone opens while "
                         "this app is running. Changes made on the phone are "
                         "saved on this computer, in the same files."
                         if editable else
                         "A view-only page of your data that the iPhone opens "
                         "while this app is running. Nothing can be changed "
                         "from the phone."), bg=COL["bg"], fg=COL["muted"],
                  font="PF.callout").pack(fill="x", padx=22)

        box = Rounded(self, fill=COL["card"], outline=COL["separator"],
                      radius=16, padx=18, pady=16)
        box.pack(fill="x", padx=22, pady=14)
        b = box.inner
        self.qr = tk.Canvas(b, width=220, height=220, bg=COL["card"],
                            highlightthickness=0)
        self.qr.pack()
        self.status = tk.Label(b, text="", bg=COL["card"], font="PF.body_b")
        self.status.pack(pady=(8, 2))
        self.url_box = tk.Frame(b, bg=COL["card"])
        self.url_box.pack(fill="x")
        row = tk.Frame(b, bg=COL["card"])
        row.pack(pady=(10, 0))
        PillButton(row, "Copy link", self._copy).pack(side="left", padx=4)
        PillButton(row, "New private link", self._new_token,
                   "plain").pack(side="left", padx=4)
        self.auto = CheckField(self, f"Turn on automatically when {APP_NAME} "
                               "opens")
        self.auto.pack(fill="x", padx=24)
        self.auto.set(server.settings.get("autostart"))
        self.auto.on_change = self._auto
        if editable:
            self.allow = CheckField(self, "Allow changes from the iPhone "
                                    "(off: the phone can only look)")
            self.allow.pack(fill="x", padx=24)
            self.allow.set(server.settings.get("allow_edit", True))
            self.allow.on_change = self._allow

        steps = Rounded(self, fill=COL["guide"], radius=14, padx=18, pady=12)
        steps.pack(fill="x", padx=22, pady=14)
        for i, t in enumerate([
                "iPhone on the same Wi-Fi as this computer (or Tailscale on "
                "both, to use it from anywhere).",
                "Open the iPhone Camera and point it at the code; tap the "
                "link.",
                "In Safari: Share > Add to Home Screen. It then opens like "
                "an app whenever this computer has the app open.",
                "If the Mac asks whether to accept incoming connections, "
                "click Allow."], 1):
            r = tk.Frame(steps.inner, bg=COL["guide"])
            r.pack(fill="x", pady=2)
            tk.Label(r, text=f"{i}", bg=COL["accent"], fg="white", width=2,
                     font="PF.caption_b").pack(side="left", anchor="n",
                                               padx=(0, 10), pady=2)
            WrapLabel(r, t, bg=COL["guide"], font="PF.callout").pack(
                side="left", fill="x", expand=True)
        self.mode.set("on" if server.running else "off")
        self._refresh()

    # ------------------------------------------------------------ actions
    def _toggle(self, v):
        if v == "on":
            if not self.server.start():
                self.mode.set("off")
        else:
            self.server.stop()
        self._refresh()

    def _auto(self, v):
        self.server.settings["autostart"] = bool(v)
        save(self.server.settings)

    def _allow(self, v):
        self.server.settings["allow_edit"] = bool(v)
        save(self.server.settings)

    def _copy(self):
        urls = self.server.urls()
        if urls:
            self.clipboard_clear()
            self.clipboard_append(urls[0][1])

    def _new_token(self):
        was = self.server.running
        self.server.stop()
        self.server.new_token()
        if was:
            self.after(300, lambda: (self.server.start(), self._refresh()))
        self._refresh()

    def _refresh(self):
        for w in self.url_box.winfo_children():
            w.destroy()
        self.qr.delete("all")
        if not self.server.running:
            self.status.configure(text=self.server.error or "Off",
                                  fg=COL["fail"] if self.server.error
                                  else COL["muted"])
            self.qr.create_text(110, 110, text="Turn on to show\nthe code",
                                fill=COL["tertiary"], font="PF.callout",
                                justify="center")
            return
        urls = self.server.urls()
        self.status.configure(text="On: scan with the iPhone camera",
                              fg=COL["ok"])
        if not urls:
            self.status.configure(text="On, but this computer has no "
                                  "network address", fg=COL["warn"])
            return
        self._draw_qr(urls[0][1])
        for label, url in urls:
            r = tk.Frame(self.url_box, bg=COL["card"])
            r.pack(fill="x", pady=1)
            tk.Label(r, text=label, bg=COL["card"], fg=COL["muted"],
                     font="PF.caption_b", width=18, anchor="w").pack(side="left")
            e = tk.Entry(r, relief="flat", bd=0, highlightthickness=0,
                         font="PF.caption", fg=COL["text"],
                         readonlybackground=COL["card"])
            e.insert(0, url)
            e.configure(state="readonly")
            e.pack(side="left", fill="x", expand=True)

    def _draw_qr(self, url):
        try:
            import qrcode
        except ImportError:
            self.qr.create_text(110, 110, text="Install 'qrcode' to show the\n"
                                "code, or type the link below\nin Safari.",
                                fill=COL["muted"], font="PF.callout",
                                justify="center")
            return
        q = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
        q.add_data(url)
        q.make(fit=True)
        m = q.get_matrix()
        n = len(m)
        cell = max(2, 220 // n)
        off = (220 - cell * n) // 2
        self.qr.create_rectangle(0, 0, 220, 220, fill="white", outline="white")
        for y, row in enumerate(m):
            for x, on in enumerate(row):
                if on:
                    self.qr.create_rectangle(off + x * cell, off + y * cell,
                                             off + (x + 1) * cell,
                                             off + (y + 1) * cell,
                                             fill="black", outline="black")
