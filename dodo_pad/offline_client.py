from __future__ import annotations

import json
import os
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, Signal

from .runtime_paths import native_helper_candidates, resolve_native_helper


class OfflineError(RuntimeError):
    pass


class OfflineClient(QObject):
    progress = Signal(dict)
    complete = Signal(dict)
    failed = Signal(str)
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

    @staticmethod
    def tool_path() -> Path | None:
        return resolve_native_helper("dodo-pad-offline", "DODO_PAD_OFFLINE")

    @property
    def busy(self) -> bool:
        return self._busy

    def _set_busy(self, value: bool) -> None:
        if self._busy != value:
            self._busy = value
            self.busy_changed.emit(value)

    def cancel(self) -> None:
        if self._process.state() != QProcess.ProcessState.NotRunning:
            self._process.kill()
            self._process.waitForFinished(1500)

    def analyse(self, *, source: Path, workspace: Path, sample_rate: int) -> None:
        if self._busy:
            raise OfflineError("Offline analysis is already running")
        tool = self.tool_path()
        if tool is None:
            searched = "\n".join(f"  - {path}" for path in native_helper_candidates("dodo-pad-offline"))
            raise OfflineError(
                "Native offline processor was not found in any supported runtime layout.\n"
                f"Searched:\n{searched}"
            )
        self._buffer = ""
        self._last_error = ""
        self._set_busy(True)
        self._process.start(str(tool), [
            "analyse", "--input", str(source), "--workspace", str(workspace),
            "--sample-rate", str(int(sample_rate)),
        ])
        if not self._process.waitForStarted(3000):
            self._set_busy(False)
            raise OfflineError("Could not start the native offline analyser")

    def _read_stdout(self) -> None:
        self._buffer += bytes(self._process.readAllStandardOutput()).decode("utf-8", errors="replace")
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            line = line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                continue
            if message.get("type") == "progress":
                self.progress.emit(message)
            elif message.get("type") == "complete":
                self.complete.emit(message)
            elif message.get("type") == "error":
                self._last_error = str(message.get("message", "Offline analysis failed"))

    def _finished(self, exit_code: int, _status: QProcess.ExitStatus) -> None:
        stderr = bytes(self._process.readAllStandardError()).decode("utf-8", errors="replace").strip()
        self._set_busy(False)
        if exit_code != 0:
            self.failed.emit(self._last_error or stderr or f"Offline analyser exited with code {exit_code}")

    def _process_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart and self._busy:
            self._set_busy(False)
            self.failed.emit(self._process.errorString() or "Offline analyser failed to start")
