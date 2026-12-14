from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QVBoxLayout,
)


class ExportDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Export")
        self.setMinimumWidth(520)
        outer = QVBoxLayout(self)
        form = QFormLayout()
        self.kind = QComboBox()
        self.kind.addItem("Audio", "audio")
        self.kind.addItem("MIDI", "midi")
        self.format = QComboBox()
        self.format.addItem("WAV (32-bit float)", "wav")
        self.format.addItem("FLAC (24-bit)", "flac")
        self.destination = QLineEdit()
        browse = QPushButton("Browse…")
        row = QHBoxLayout(); row.addWidget(self.destination, 1); row.addWidget(browse)
        form.addRow("Type", self.kind)
        form.addRow("Format", self.format)
        form.addRow("Destination", row)
        outer.addLayout(form)
        note = QLabel("Exports are derived artifacts. The editable DoDo Pad session is not modified.")
        note.setWordWrap(True)
        outer.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Save)
        outer.addWidget(buttons)
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject)
        browse.clicked.connect(self._browse)
        self.kind.currentIndexChanged.connect(self._kind_changed)
        self._kind_changed()

    def _kind_changed(self) -> None:
        self.format.setEnabled(self.kind.currentData() == "audio")

    def _browse(self) -> None:
        kind = self.kind.currentData()
        if kind == "midi":
            path, _ = QFileDialog.getSaveFileName(self, "Export MIDI", "", "MIDI files (*.mid)")
        else:
            fmt = self.format.currentData()
            filt = "FLAC files (*.flac)" if fmt == "flac" else "WAV files (*.wav)"
            path, _ = QFileDialog.getSaveFileName(self, "Export Audio", "", filt)
        if path:
            self.destination.setText(path)

    def specification(self) -> dict[str, Any]:
        return {
            "kind": str(self.kind.currentData()),
            "format": str(self.format.currentData()),
            "destination": str(Path(self.destination.text()).expanduser()),
            "overwrite": False,
        }
