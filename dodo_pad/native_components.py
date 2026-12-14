from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

from PySide6.QtCore import QObject, QProcess, Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QPlainTextEdit,
    QPushButton, QVBoxLayout,
)

from .native_cache import native_cache_dir
from .runtime_paths import resolve_native_helper

MODULES = ("jack", "aubio", "sndfile", "samplerate")


def source_build_script() -> Path:
    return Path(__file__).resolve().parent / "native" / "build-native.sh"


def dependency_status() -> dict[str, bool]:
    status = {
        "c++": shutil.which("c++") is not None,
        "pkg-config": shutil.which("pkg-config") is not None,
    }
    for module in MODULES:
        if not status["pkg-config"]:
            status[module] = False
            continue
        result = subprocess.run(
            ["pkg-config", "--exists", module],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        status[module] = result.returncode == 0
    return status


class NativeBuilder(QObject):
    build_started = Signal(str)
    build_output = Signal(str)
    build_succeeded = Signal(str)
    build_failed = Signal(str, str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._process = QProcess(self)
        self._process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._process.readyReadStandardOutput.connect(self._read_output)
        self._process.finished.connect(self._finished)
        self._output = ""
        self._build_dir = native_cache_dir()

    @property
    def running(self) -> bool:
        return self._process.state() != QProcess.ProcessState.NotRunning

    @property
    def build_dir(self) -> Path:
        return self._build_dir

    def missing_dependencies(self) -> list[str]:
        status = dependency_status()
        labels = {
            "c++": "C++ compiler",
            "pkg-config": "pkg-config",
            "jack": "JACK development files",
            "aubio": "aubio development files",
            "sndfile": "libsndfile development files",
            "samplerate": "libsamplerate development files",
        }
        return [labels[key] for key, found in status.items() if not found]

    def can_build(self) -> bool:
        return source_build_script().is_file() and not self.missing_dependencies()

    def build(self) -> bool:
        if self.running or not self.can_build():
            return False
        script = source_build_script()
        self._build_dir = native_cache_dir()
        self._output = ""
        self._process.setWorkingDirectory(str(script.parents[2]))
        self.build_started.emit(str(self._build_dir))
        self._process.start(str(script), ["--skip-tests", "--build-dir", str(self._build_dir)])
        return True

    def _read_output(self) -> None:
        text = bytes(self._process.readAllStandardOutput()).decode("utf-8", errors="replace")
        if text:
            self._output += text
            self.build_output.emit(text)

    def _finished(self, exit_code: int, _status: QProcess.ExitStatus) -> None:
        self._read_output()
        if exit_code == 0:
            self.build_succeeded.emit(str(self._build_dir))
        else:
            self.build_failed.emit(f"Native component build failed with exit code {exit_code}.", self._output.strip())


class NativeComponentsDialog(QDialog):
    def __init__(self, builder: NativeBuilder, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("DoDo Pad Native Components")
        self.resize(680, 520)
        self._builder = builder
        self._builder.build_started.connect(self._build_started)
        self._builder.build_output.connect(self._append_output)
        self._builder.build_succeeded.connect(self._build_succeeded)
        self._builder.build_failed.connect(self._build_failed)

        outer = QVBoxLayout(self)
        intro = QLabel(
            "DoDo Pad uses two native helpers for live audio and offline analysis. "
            "They are built into the XDG cache and reused until the native code changes."
        )
        intro.setWordWrap(True)
        outer.addWidget(intro)

        self.form = QFormLayout()
        self.labels: dict[str, QLabel] = {}
        for key, title in (
            ("c++", "C++ compiler"), ("pkg-config", "pkg-config"),
            ("jack", "JACK development"), ("aubio", "aubio development"),
            ("sndfile", "libsndfile development"), ("samplerate", "libsamplerate development"),
            ("engine", "Audio engine"), ("offline", "Offline processor"),
            ("cache", "XDG build cache"),
        ):
            label = QLabel("Checking…")
            label.setTextInteractionFlags(label.textInteractionFlags())
            self.labels[key] = label
            self.form.addRow(title, label)
        outer.addLayout(self.form)

        row = QHBoxLayout()
        self.build_button = QPushButton("Build Components")
        self.build_button.clicked.connect(self._build)
        row.addWidget(self.build_button)
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(self.refresh)
        row.addWidget(self.refresh_button)
        row.addStretch(1)
        outer.addLayout(row)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("Build output appears here.")
        outer.addWidget(self.log, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)
        self.refresh()

    def refresh(self) -> None:
        status = dependency_status()
        for key in ("c++", "pkg-config", *MODULES):
            self.labels[key].setText("Found" if status[key] else "Missing")
        engine = resolve_native_helper("dodo-pad-engine", "DODO_PAD_ENGINE")
        offline = resolve_native_helper("dodo-pad-offline", "DODO_PAD_OFFLINE")
        self.labels["engine"].setText(str(engine) if engine else "Not built / not installed")
        self.labels["offline"].setText(str(offline) if offline else "Not built / not installed")
        self.labels["cache"].setText(str(native_cache_dir()))
        ready = all(status.values()) and source_build_script().is_file() and not self._builder.running
        self.build_button.setEnabled(ready)
        self.build_button.setText("Rebuild Components" if engine and offline else "Build Components")
        self.refresh_button.setEnabled(not self._builder.running)

    def _build(self) -> None:
        self.log.clear()
        if not self._builder.build():
            self.refresh()

    def _build_started(self, build_dir: str) -> None:
        self.log.appendPlainText(f"Building into {build_dir}\n")
        self.build_button.setEnabled(False)
        self.refresh_button.setEnabled(False)

    def _append_output(self, text: str) -> None:
        self.log.moveCursor(QTextCursor.MoveOperation.End)
        self.log.insertPlainText(text)
        self.log.moveCursor(QTextCursor.MoveOperation.End)

    def _build_succeeded(self, _build_dir: str) -> None:
        self.log.appendPlainText("\nNative components built successfully.")
        self.refresh()

    def _build_failed(self, message: str, details: str) -> None:
        if details and details not in self.log.toPlainText():
            self.log.appendPlainText(details)
        self.log.appendPlainText("\n" + message)
        self.refresh()
