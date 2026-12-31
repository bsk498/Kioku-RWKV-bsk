"""Anki's own sync server on this computer, and a relay in front of it that is slow, broken or silent when told to.

    from sync138 import Server
    server = Server()            # user "a", password "b", an empty account
    server.url                   # the relay's address: what a profile syncs with
    server.delay = 1.5           # seconds each request is kept
    server.how = "drop"          # "pass", "drop" (hangs up), "silent" (never answers), or a status such as 403 or 500
    server.asked                 # what was asked since server.asked.clear(), by name ("meta", "start", "begin" ...)
    server.stop()

    answers(mw, lambda: 1)       # mw, a stand-in for Anki's window, says what is new on AnkiWeb (0: nothing)

Only for processes of a test: it takes the proxy's variables out of this one, so that its own address is reached.
"""

from __future__ import annotations

import http.client
import http.server
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types

for _name in [k for k in os.environ if k.lower().endswith("_proxy")]:
    del os.environ[_name]
os.environ["NO_PROXY"] = "127.0.0.1"
START = "import ctypes; ctypes.CDLL(None).prctl(1, 9); from anki._backend import RustBackend as R; R.syncserver()"


def answers(mw, required=lambda: 1) -> None:
    """mw, a stand-in, answers Anki's question for a sync's status (-138: a sync nobody tapped asks it first): 0 nothing
    new, 1 an ordinary sync, 2 a full one."""
    from concurrent.futures import Future

    def run_in_background(task, on_done, uses_collection=True) -> None:
        done = Future()
        done.set_result(task())
        on_done(done)

    mw.taskman = types.SimpleNamespace(run_in_background=run_in_background)
    mw.toolbar = types.SimpleNamespace(set_sync_status=lambda status: None)
    mw.media_syncer.start = lambda is_periodic_sync=False: None
    mw.col.sync_status = lambda auth: types.SimpleNamespace(NO_CHANGES=0, required=required(), new_endpoint="")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Server:
    def __init__(self, folder: str | None = None) -> None:
        self.folder = folder or tempfile.mkdtemp(prefix="kc-sync-")
        self.own = folder is None
        self.port, self.delay, self.how = _free_port(), 0.0, "pass"
        self.asked: list[str] = []
        self.silent = threading.Event()  # set: those that wait for ever hang up
        env = {
            **os.environ,
            "PYTHONPATH": os.path.join(os.environ["KIOKU_REAL"], "wheel"),
            "SYNC_USER1": "a:b",
            "SYNC_BASE": self.folder,
            "SYNC_HOST": "127.0.0.1",
            "SYNC_PORT": str(self.port),
            "RUST_LOG": "error",
        }
        self.server = subprocess.Popen([sys.executable, "-c", START], env=env)
        outer = self

        class Relay(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_args) -> None:
                pass

            def do_POST(self) -> None:  # noqa: N802
                outer._pass_on(self)

            do_GET = do_POST  # noqa: N815

        self.relay = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Relay)
        self.relay.daemon_threads = True
        self.relay.handle_error = lambda *_a: None  # (the one that asked hung up)
        threading.Thread(target=self.relay.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.relay.server_port}/"
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", self.port), 0.2).close()
                break
            except OSError:
                time.sleep(0.1)

    def _pass_on(self, r: http.server.BaseHTTPRequestHandler) -> None:
        body = b""
        if r.headers.get("Transfer-Encoding", "").lower() == "chunked":
            while n := int(r.rfile.readline().strip() or b"0", 16):
                body += r.rfile.read(n)
                r.rfile.readline()
            r.rfile.readline()
        else:
            body = r.rfile.read(int(r.headers.get("Content-Length") or 0))
        self.asked.append(r.path.rsplit("/", 1)[-1])
        time.sleep(self.delay)
        if self.how in ("drop", "silent"):
            if self.how == "silent":
                self.silent.wait(120)
            r.close_connection = True
            r.connection.shutdown(socket.SHUT_RDWR)
            return
        if self.how != "pass":
            r.send_response(int(self.how))
            r.send_header("Content-Length", "2")
            r.end_headers()
            r.wfile.write(b"no")
            return
        onward = http.client.HTTPConnection("127.0.0.1", self.port)
        left_out = ("transfer-encoding", "content-length", "host")
        onward.request(r.command, r.path, body, {k: v for k, v in r.headers.items() if k.lower() not in left_out})
        answer = onward.getresponse()
        out = answer.read()
        r.send_response(answer.status)
        for k, v in answer.getheaders():
            if k.lower() not in ("transfer-encoding", "content-length", "connection"):
                r.send_header(k, v)
        r.send_header("Content-Length", str(len(out)))
        r.end_headers()
        r.wfile.write(out)

    def stop(self) -> None:
        self.silent.set()
        self.server.kill()
        self.relay.shutdown()
        if self.own:
            shutil.rmtree(self.folder, ignore_errors=True)
