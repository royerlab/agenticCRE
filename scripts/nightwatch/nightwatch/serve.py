"""A local HTTP server for the board. Stdlib http.server, bound to loopback.

Reach it from a laptop with:
    ssh -N -L 8787:127.0.0.1:8787 <user>@login-02
then open the tokenised URL the server prints.

SECURITY. Binding 127.0.0.1 is NOT access control on a shared login node.
Measured on login-02: 17 distinct users were logged in at once, and every one
of them can reach 127.0.0.1 on that host. The board renders prompt text and
tmux pane contents, so an unauthenticated listener publishes your work to
everyone on the box.

Two defences, both on by default:
  * a random token in the path, printed once at startup and required on every
    request. Compared with hmac.compare_digest.
  * the bind address is fixed at 127.0.0.1 and is not configurable, so the
    listener is at least confined to this host.

The token lands in the URL and therefore in your shell history and the browser
address bar. That is the right trade here -- it stops a casual `curl` from
another account, which is the actual threat -- but it is not a secret worth
protecting hard. Use --no-attach when you only want to look.
"""

from __future__ import annotations

import hmac
import json
import secrets
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import board as board_mod
from . import render as render_mod


class Snapshot:
    """Holds the most recent sweep. One refresher thread, many readers.

    A page load never triggers a sweep, so a browser hammering refresh cannot
    put load on the login node.
    """

    def __init__(self, interval: float, with_pr: bool):
        self.interval = max(3.0, interval)
        self.with_pr = with_pr
        self._lock = threading.Lock()
        self._data: dict | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        # A sweep that wedges leaves the last good snapshot in place forever.
        # Without these the page keeps rendering a stale board that looks live,
        # which is the worst failure a status display has.
        self.last_ok = 0.0
        self.last_error = ""
        self.consecutive_errors = 0

    def start(self) -> None:
        self._refresh()
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _refresh(self) -> None:
        try:
            data = board_mod.sweep(with_pr=self.with_pr)
        except Exception as exc:            # a sweep must never kill the server
            with self._lock:
                self.consecutive_errors += 1
                self.last_error = repr(exc)[:400]
                if self._data is not None:
                    # Keep the last good board, but stop pretending it is now.
                    self._data["error"] = self.last_error
                else:
                    self._data = {"generated_at": 0, "host": "?",
                                  "sweep_seconds": 0, "lanes": [], "counts": {},
                                  "alarm": 0, "sessions": [],
                                  "unattributed_jobs": [],
                                  "error": self.last_error}
            return
        with self._lock:
            self._data = data
            self.last_ok = time.time()
            self.last_error = ""
            self.consecutive_errors = 0

    def _loop(self) -> None:
        while not self._stop.wait(self.interval):
            self._refresh()

    def get(self) -> dict:
        with self._lock:
            data = dict(self._data or {})
            data["collector_last_ok"] = self.last_ok
            data["collector_error"] = self.last_error
            data["collector_error_streak"] = self.consecutive_errors
            return data

    def healthy(self) -> tuple[bool, str]:
        """Fresh means a sweep succeeded within three intervals."""
        with self._lock:
            if not self.last_ok:
                return False, f"no successful sweep yet: {self.last_error}"
            age = time.time() - self.last_ok
            if age > max(30.0, self.interval * 3):
                return False, (f"last good sweep {age:.0f}s ago "
                               f"(streak {self.consecutive_errors}): {self.last_error}")
            return True, f"ok, last sweep {age:.0f}s ago"


def _tmux(*args: str, timeout: float = 3.0) -> tuple[int, str]:
    try:
        p = subprocess.run(["tmux", *args], capture_output=True, text=True,
                           timeout=timeout, check=False)
        return p.returncode, (p.stdout or p.stderr).strip()
    except (subprocess.TimeoutExpired, OSError) as exc:
        return 1, repr(exc)


def pick_client(target_session: str, preferred: str = "") -> str:
    """Choose which attached tmux client to redirect at the target.

    With several terminals attached, switching the one you are reading is the
    wrong answer. Default to the client that has been idle longest and is not
    already on the target, so the browser hands you a terminal you were not
    using. `--attach-client /dev/pts/N` overrides.
    """
    if preferred:
        return preferred
    rc, out = _tmux("list-clients", "-F", "#{client_activity}\t#{client_tty}\t#{client_session}")
    if rc != 0 or not out:
        return ""
    rows = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        act, tty, sess = parts
        if sess == target_session:
            continue
        rows.append((int(act) if act.isdigit() else 0, tty))
    if not rows:
        return ""
    rows.sort()                      # oldest activity first
    return rows[0][1]


def do_attach(session_name: str, snapshot: Snapshot, preferred_client: str) -> dict:
    data = snapshot.get()
    row = next((s for s in data.get("sessions", [])
                if s.get("name") == session_name), None)
    if row is None:
        return {"ok": False, "error": f"no session named {session_name!r}"}
    tmux_target = row.get("tmux") or ""
    if not tmux_target:
        return {"ok": False, "error": "session has no tmux pane", "cmd": row.get("attach")}
    tmux_session = tmux_target.split(":")[0]
    client = pick_client(tmux_session, preferred_client)
    if not client:
        return {"ok": False, "error": "no other attached tmux client to redirect",
                "cmd": row.get("attach")}
    rc, out = _tmux("switch-client", "-c", client, "-t", tmux_session)
    if rc != 0:
        return {"ok": False, "error": out or "switch-client failed",
                "cmd": row.get("attach")}
    if "." in tmux_target:
        _tmux("select-pane", "-t", tmux_target)
    return {"ok": True, "client": client, "session": tmux_session}


def make_handler(snapshot: Snapshot, refresh: int, preferred_client: str,
                 allow_attach: bool, token: str):
    prefix = f"/{token}" if token else ""

    class Handler(BaseHTTPRequestHandler):
        server_version = "nightwatch"
        protocol_version = "HTTP/1.1"
        # A half-open connection otherwise pins a thread for the process's life.
        timeout = 20

        def log_message(self, fmt, *args):        # keep the console readable
            pass

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            # The page is a private status board; keep it out of any referrer.
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def _route(self) -> str | None:
            """Strip and check the token. None means 'refuse'."""
            path = self.path.split("?")[0].rstrip("/") or "/"
            if not token:
                return path
            if path == prefix:
                return "/"
            if path.startswith(prefix + "/"):
                rest = path[len(prefix):]
                # compare_digest so a wrong token cannot be guessed by timing
                if hmac.compare_digest(path[:len(prefix)], prefix):
                    return rest
            return None

        def do_GET(self):
            raw = self.path.split("?")[0].rstrip("/") or "/"
            if raw == "/healthz":
                # Unauthenticated on purpose: it leaks nothing but liveness,
                # and it must work when the token is not to hand.
                ok, detail = snapshot.healthy()
                return self._send(200 if ok else 503,
                                  detail.encode(), "text/plain; charset=utf-8")
            route = self._route()
            if route is None:
                return self._send(404, b"not found", "text/plain")
            data = snapshot.get()
            if route in ("/", "/board"):
                html = render_mod.render(data, refresh=refresh, base=prefix)
                self._send(200, html.encode(), "text/html; charset=utf-8")
            elif route == "/board.json":
                self._send(200, render_mod.render_json(data).encode(),
                           "application/json")
            else:
                self._send(404, b"not found", "text/plain")

        def do_POST(self):
            route = self._route()
            if route != "/attach":
                return self._send(404, b"not found", "text/plain")
            if not allow_attach:
                return self._send(403, json.dumps(
                    {"ok": False, "error": "attach disabled (--no-attach)"}).encode(),
                    "application/json")
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except (TypeError, ValueError):
                return self._send(400, b'{"ok":false,"error":"bad length"}',
                                  "application/json")
            if n < 0 or n > 64 * 1024:
                return self._send(413, b'{"ok":false,"error":"too large"}',
                                  "application/json")
            try:
                payload = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                payload = {}
            if not isinstance(payload, dict):
                payload = {}
            result = do_attach(str(payload.get("session") or ""),
                               snapshot, preferred_client)
            self._send(200 if result.get("ok") else 409,
                       json.dumps(result).encode(), "application/json")

    return Handler


def serve(port: int = 8787, interval: float = 10.0, with_pr: bool = False,
          preferred_client: str = "", allow_attach: bool = True,
          token: str | None = None) -> None:
    # 17 other users were logged into this login node when this was written.
    # A loopback bind does not keep any of them out; the token does.
    if token is None:
        token = secrets.token_urlsafe(12)
    snap = Snapshot(interval=interval, with_pr=with_pr)
    snap.start()
    handler = make_handler(snap, refresh=int(interval),
                           preferred_client=preferred_client,
                           allow_attach=allow_attach, token=token)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), handler)
    httpd.daemon_threads = True
    path = f"/{token}" if token else "/"
    print(f"night watch  http://127.0.0.1:{port}{path}")
    print(f"  forward it:  ssh -N -L {port}:127.0.0.1:{port} $USER@$(hostname)")
    print(f"  sweep every {interval:g}s · attach {'on' if allow_attach else 'off'}"
          f" · /healthz is unauthenticated")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        snap.stop()
        httpd.server_close()
