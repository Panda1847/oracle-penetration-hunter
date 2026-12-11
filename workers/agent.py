"""HTTP worker node that accepts jobs and posts results back to the master."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ssl
from typing import Optional
from uuid import uuid4

from oracle.core.models import Action
from oracle.runtime.executor import Executor

from .auth import WorkerAuth


class WorkerAgent:
    """Remote worker HTTP server."""

    def __init__(
        self,
        worker_id: str,
        capabilities: list[str],
        shared_secret: str = "",
        host: str = "127.0.0.1",
        port: int = 0,
        tls_certfile: str = "",
        tls_keyfile: str = "",
        tls_ca_file: str = "",
        require_client_cert: bool = False,
        *,
        executor: Executor | None = None,
    ):
        self.worker_id = worker_id
        self.capabilities = list(capabilities or ["*"])
        self.auth = WorkerAuth(shared_secret)
        self.host = host
        self.port = port
        self.tls_certfile = tls_certfile
        self.tls_keyfile = tls_keyfile
        self.tls_ca_file = tls_ca_file
        self.require_client_cert = require_client_cert
        self.executor = executor
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    @property
    def endpoint(self) -> str:
        if not self._server:
            raise RuntimeError("worker agent not started")
        return f"http://{self.host}:{self._server.server_port}"

    def start(self):
        if self._server:
            return
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path != "/health":
                    self.send_response(404)
                    self.end_headers()
                    return
                payload = {
                    "worker_id": outer.worker_id,
                    "capabilities": outer.capabilities,
                    "status": "ok",
                }
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(payload).encode("utf-8"))

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0") or "0")
                payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                if self.path != "/jobs" or not outer.auth.verify(payload, self.headers):
                    self.send_response(403)
                    self.end_headers()
                    return
                try:
                    action = Action(tool=payload["tool"], target=payload["target"],
                                    args=payload.get("args", {}), timeout=int(payload["timeout_seconds"]))
                    if outer.executor is None or not isinstance(payload["command"], str):
                        raise ValueError("worker has no local authorization")
                    if "*" not in outer.capabilities and action.tool not in outer.capabilities:
                        raise ValueError("worker lacks capability")
                    outer.executor.checked_command(action, payload["command"])
                except Exception:
                    self.send_error(403, "job authorization denied")
                    return
                job_id = str(payload.get("job_id") or uuid4().hex)
                callback_url = str(payload.get("callback_url", ""))
                threading.Thread(
                    target=outer._execute_and_callback,
                    args=(job_id, action, payload["command"], callback_url),
                    daemon=True,
                ).start()
                response = {"accepted": True, "job_id": job_id, "worker_id": outer.worker_id}
                self.send_response(202)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(response).encode("utf-8"))

            def log_message(self, _fmt, *_args):
                return

        self._server = ThreadingHTTPServer((self.host, self.port), Handler)
        if self.tls_certfile and self.tls_keyfile:
            context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
            context.load_cert_chain(certfile=self.tls_certfile, keyfile=self.tls_keyfile)
            if self.tls_ca_file:
                context.load_verify_locations(cafile=self.tls_ca_file)
            if self.require_client_cert:
                context.verify_mode = ssl.CERT_REQUIRED
            self._server.socket = context.wrap_socket(self._server.socket, server_side=True)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self):
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None

    def _execute_and_callback(self, job_id: str, action: Action, command: str, callback_url: str):
        result = self.executor.run(action, expected_command=command)
        timeout_seconds = action.timeout
        callback_payload = {
            "job_id": job_id,
            "worker_id": self.worker_id,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "returncode": result.returncode,
            "duration_ms": int(result.duration * 1000),
            "timed_out": result.timeout_hit,
        }
        headers = {"Content-Type": "application/json", **self.auth.sign(callback_payload)}
        context = None
        if callback_url.startswith("https://") and self.tls_ca_file:
            context = ssl.create_default_context(cafile=self.tls_ca_file)
            if self.tls_certfile and self.tls_keyfile:
                context.load_cert_chain(certfile=self.tls_certfile, keyfile=self.tls_keyfile)
        req = urllib.request.Request(
            callback_url,
            data=json.dumps(callback_payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=max(5, timeout_seconds), context=context):
                return
        except Exception:
            return
