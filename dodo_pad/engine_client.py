from __future__ import annotations

import json
import os
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable

from .runtime_paths import native_helper_candidates, resolve_native_helper


class EngineError(RuntimeError):
    pass


class EngineClient:
    """Owns the native engine process and a JSON-lines Unix socket connection."""

    def __init__(self, on_message: Callable[[dict[str, Any]], None]) -> None:
        self._on_message = on_message
        self._process: subprocess.Popen[str] | None = None
        self._sock: socket.socket | None = None
        self._reader: threading.Thread | None = None
        self._send_lock = threading.Lock()
        self._stop = threading.Event()
        self.socket_path = str(Path(tempfile.gettempdir()) / f"dodo-pad-{os.getuid()}-{os.getpid()}.sock")

    @staticmethod
    def _engine_path() -> Path | None:
        return resolve_native_helper("dodo-pad-engine", "DODO_PAD_ENGINE")

    def start(self) -> None:
        engine = self._engine_path()
        if engine is None:
            searched = "\n".join(f"  - {path}" for path in native_helper_candidates("dodo-pad-engine"))
            raise EngineError(
                "Native audio engine was not found in any supported runtime layout.\n"
                f"Searched:\n{searched}"
            )
        try:
            os.unlink(self.socket_path)
        except FileNotFoundError:
            pass
        self._process = subprocess.Popen(
            [str(engine), "--socket", self.socket_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        deadline = time.monotonic() + 5.0
        last_error: Exception | None = None
        while time.monotonic() < deadline:
            if self._process.poll() is not None:
                stderr = self._process.stderr.read() if self._process.stderr else ""
                raise EngineError(f"Audio engine exited during startup.\n{stderr.strip()}")
            if os.path.exists(self.socket_path):
                try:
                    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    sock.connect(self.socket_path)
                    self._sock = sock
                    break
                except OSError as exc:
                    last_error = exc
            time.sleep(0.05)
        else:
            raise EngineError(f"Could not connect to audio engine: {last_error or 'startup timeout'}")

        self._stop.clear()
        self._reader = threading.Thread(target=self._reader_loop, name="DoDoEngineReader", daemon=True)
        self._reader.start()
        self.send({"cmd": "hello"})
        self.send({"cmd": "list_ports"})

    def _reader_loop(self) -> None:
        assert self._sock is not None
        fp = self._sock.makefile("r", encoding="utf-8", newline="\n")
        try:
            for line in fp:
                if self._stop.is_set():
                    return
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                self._on_message(obj)
        finally:
            fp.close()

    def send(self, message: dict[str, Any]) -> None:
        if self._sock is None:
            raise EngineError("Audio engine is not connected")
        data = (json.dumps(message, separators=(",", ":")) + "\n").encode("utf-8")
        with self._send_lock:
            self._sock.sendall(data)

    def stop(self) -> None:
        self._stop.set()
        if self._sock is not None:
            try:
                self.send({"cmd": "quit"})
            except Exception:
                pass
            try:
                self._sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self._sock.close()
            self._sock = None
        if self._process is not None:
            try:
                self._process.wait(timeout=1.5)
            except subprocess.TimeoutExpired:
                self._process.terminate()
                try:
                    self._process.wait(timeout=1.0)
                except subprocess.TimeoutExpired:
                    self._process.kill()
            self._process = None
        try:
            os.unlink(self.socket_path)
        except FileNotFoundError:
            pass
