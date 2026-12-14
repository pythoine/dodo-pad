from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QProcess, Signal

from .runtime_paths import export_worker_command


class ExportError(RuntimeError):
    pass


class ExportClient(QObject):
    progress = Signal(dict)
    complete = Signal(dict)
    failed = Signal(str)
    cancelled = Signal()
    busy_changed = Signal(bool)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._process = QProcess(self)
        self._process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self._process.readyReadStandardOutput.connect(self._read_stdout)
        self._process.finished.connect(self._finished)
        self._process.errorOccurred.connect(self._process_error)
        self._buffer = ""
        self._last_error = ""
        self._busy = False
        self._cancel_requested = False

    @property
    def busy(self) -> bool:
        return self._busy

    def _set_busy(self, value: bool) -> None:
        if self._busy == value:
            return
        self._busy = value
        self.busy_changed.emit(value)

    def cancel(self) -> None:
        if self._process.state() != QProcess.ProcessState.NotRunning:
            self._cancel_requested = True
            self._process.terminate()
            if not self._process.waitForFinished(1500):
                self._process.kill()
                self._process.waitForFinished(1500)

    def start(self, snapshot_path: Path, specification_path: Path) -> None:
        if self._busy:
            raise ExportError("An export is already running")
        self._buffer = ""
        self._last_error = ""
        self._cancel_requested = False
        self._set_busy(True)
        program, arguments = export_worker_command(snapshot_path, specification_path)
        self._process.start(program, arguments)
        if not self._process.waitForStarted(3000):
            self._set_busy(False)
            raise ExportError("Could not start the export worker")

    def _read_stdout(self) -> None:
        data = bytes(self._process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self._buffer += data
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            line = line.strip()
            if not line:
                continue
            try:
                message: dict[str, Any] = json.loads(line)
            except json.JSONDecodeError:
                continue
            kind = message.get("type")
            if kind == "progress":
                self.progress.emit(message)
            elif kind == "complete":
                self.complete.emit(message)
            elif kind == "error":
                self._last_error = str(message.get("message", "Export failed"))

    def _finished(self, exit_code: int, _status: QProcess.ExitStatus) -> None:
        stderr = bytes(self._process.readAllStandardError()).decode("utf-8", errors="replace").strip()
        self._set_busy(False)
        if self._cancel_requested:
            self._cancel_requested = False
            self.cancelled.emit()
            return
        if exit_code != 0:
            self.failed.emit(self._last_error or stderr or f"Export worker exited with code {exit_code}")

    def _process_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart and self._busy:
            self._set_busy(False)
            self.failed.emit(self._process.errorString() or "Export worker failed to start")
