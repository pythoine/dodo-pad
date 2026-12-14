from __future__ import annotations

import html
import json
import os
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QAction, QDesktopServices, QIcon, QKeySequence, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication, QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QFrame,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox, QProgressBar,
    QPushButton, QSlider, QStyle, QStyleOptionComboBox, QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from . import APP_NAME, __version__
from .engine_client import EngineClient, EngineError
from .export_client import ExportClient, ExportError
from .export_dialog import ExportDialog
from .offline_client import OfflineClient, OfflineError
from .output_ports import pair_playback_ports
from .playback import SessionPlayback, format_msec
from .native_components import NativeBuilder, NativeComponentsDialog
from .session import SESSION_SUFFIX, SessionWorkspace
from .visualizer import LiveVisualiser


class MessageBridge(QObject):
    message = Signal(dict)


class CleanComboBox(QComboBox):
    """Combo box with an app-painted chevron instead of the platform arrow glyph."""

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        arrow_rect = self.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox,
            option,
            QStyle.SubControl.SC_ComboBoxArrow,
            self,
        )
        if not arrow_rect.isValid():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(self.palette().color(self.foregroundRole()))
        pen.setWidthF(1.5)
        painter.setPen(pen)
        cx = arrow_rect.center().x()
        cy = arrow_rect.center().y()
        painter.drawLine(cx - 4, cy - 2, cx, cy + 2)
        painter.drawLine(cx, cy + 2, cx + 4, cy - 2)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.resize(980, 760)
        self.setMinimumSize(760, 620)
        self._bridge = MessageBridge()
        self._bridge.message.connect(self._on_engine_message)
        self._engine = EngineClient(self._bridge.message.emit)
        self._running = False
        self._engine_connected = False
        self._recording = False
        self._sample_rate = 48000
        self._last_recording_frames = 0
        self._session = SessionWorkspace(__version__)
        self._pending_session: SessionWorkspace | None = None
        self._offline_pending_session: SessionWorkspace | None = None
        self._offline = OfflineClient(self)
        self._offline.progress.connect(self._on_offline_progress)
        self._offline.complete.connect(self._on_offline_complete)
        self._offline.failed.connect(self._on_offline_failed)
        self._offline.busy_changed.connect(self._on_busy_changed)
        self._export = ExportClient(self)
        self._export.progress.connect(self._on_export_progress)
        self._export.complete.connect(self._on_export_complete)
        self._export.failed.connect(self._on_export_failed)
        self._export.cancelled.connect(self._on_export_cancelled)
        self._export.busy_changed.connect(self._on_busy_changed)
        self._export_temp: tempfile.TemporaryDirectory[str] | None = None
        self._playback = SessionPlayback(self)
        self._playback.position_changed.connect(self._on_playback_position)
        self._playback.duration_changed.connect(self._on_playback_duration)
        self._playback.state_changed.connect(self._on_playback_state)
        self._playback.error.connect(self._on_playback_error)
        self._native_builder = NativeBuilder(self)
        self._native_builder.build_started.connect(self._native_build_started)
        self._native_builder.build_succeeded.connect(self._native_build_succeeded)
        self._native_builder.build_failed.connect(self._native_build_failed)
        self._native_dialog: NativeComponentsDialog | None = None
        self._about_dialog: QDialog | None = None
        self._shortcuts_dialog: QDialog | None = None
        self._shortcut_actions: list[tuple[str, QAction]] = []
        self._pending_routed_recording: Path | None = None

        asset = Path(__file__).resolve().parent / "assets" / "dodo-pad.png"
        self._icon = QIcon(str(asset))
        self.setWindowIcon(self._icon)
        self._build_ui()
        self._build_menu()
        self._apply_palette()
        self._update_title()

        self._start_engine(offer_build=True)
        self._refresh_playback()
        self._update_controls()

    def _apply_palette(self) -> None:
        self.setStyleSheet("""
            QMainWindow, QWidget { background: #202328; color: #f4f0df; }
            QFrame#card { background: #181b1f; border: 1px solid #363b43; border-radius: 12px; }
            QLabel { background: transparent; border: none; }
            QLabel#note { font-size: 92px; font-weight: 700; }
            QLabel#pitch { font-size: 25px; }
            QLabel#muted { color: #8f969f; font-size: 14px; }
            QComboBox, QPushButton { background: #2b3037; color: #f4f0df; border: 1px solid #4a515b; border-radius: 7px; padding: 7px 10px; }
            QComboBox { padding-right: 34px; }
            QComboBox::drop-down { width: 28px; border: 0; background: transparent; }
            QComboBox::down-arrow { image: none; width: 0; height: 0; }
            QPushButton:disabled, QComboBox:disabled { color: #777d84; }
            QProgressBar { background: #15181c; border: 1px solid #414750; border-radius: 5px; text-align: center; }
            QProgressBar::chunk { background: #4b8fdc; border-radius: 4px; }
            QTabWidget::pane { border: 0; }
            QTabBar::tab { background: #181b1f; padding: 9px 18px; margin-right: 4px; }
            QTabBar::tab:selected { background: #2b3037; }
            QDialog#keyboardShortcutsDialog { background: #202328; color: #f4f0df; }
            QDialog#keyboardShortcutsDialog QLineEdit,
            QDialog#keyboardShortcutsDialog QComboBox { background: #2b3037; color: #f4f0df; border: 1px solid #4a515b; border-radius: 5px; padding: 6px 9px; }
            QDialog#keyboardShortcutsDialog QLineEdit:focus,
            QDialog#keyboardShortcutsDialog QComboBox:focus { border-color: #6b7684; }
            QComboBox#keyboardShortcutsMenu QAbstractItemView { background: #25292f; color: #f4f0df; selection-background-color: #3a424c; selection-color: #ffffff; }
            QDialog#keyboardShortcutsDialog QTableWidget { background: #202328; alternate-background-color: #25292f; color: #f4f0df; gridline-color: #343a42; border: 1px solid #3d444d; border-radius: 5px; }
            QDialog#keyboardShortcutsDialog QTableWidget::item { padding: 4px 6px; }
            QDialog#keyboardShortcutsDialog QTableWidget::item:selected { background: #3a424c; color: #ffffff; }
            QDialog#keyboardShortcutsDialog QHeaderView::section { background: #2b3037; color: #f4f0df; padding: 6px; border: 0; border-right: 1px solid #3d444d; border-bottom: 1px solid #3d444d; font-weight: 700; }
            QDialog#keyboardShortcutsDialog QPushButton { min-height: 20px; }
            QDialog#keyboardShortcutsDialog QScrollBar:vertical,
            QDialog#keyboardShortcutsDialog QScrollBar:horizontal { background: #202328; border: none; width: 10px; height: 10px; }
            QDialog#keyboardShortcutsDialog QScrollBar::handle:vertical,
            QDialog#keyboardShortcutsDialog QScrollBar::handle:horizontal { background: #4a515b; border-radius: 5px; min-width: 20px; min-height: 20px; }
            QMenuBar, QMenu, QStatusBar { background: #181b1f; color: #f4f0df; }
        """)

    def _build_menu(self) -> None:
        self.file_menu = self.menuBar().addMenu("&File")
        new_action = QAction("New Session", self); new_action.setShortcut(QKeySequence.StandardKey.New); new_action.triggered.connect(self._new_session)
        open_action = QAction("Open Session…", self); open_action.setShortcut(QKeySequence.StandardKey.Open); open_action.triggered.connect(self._open_session)
        self.open_recording_action = QAction("Open Recording…", self); self.open_recording_action.setShortcut(QKeySequence("Ctrl+Shift+O")); self.open_recording_action.triggered.connect(self._open_recording)
        save_action = QAction("Save Session", self); save_action.setShortcut(QKeySequence.StandardKey.Save); save_action.triggered.connect(self._save_session)
        save_as_action = QAction("Save Session As…", self); save_as_action.setShortcut(QKeySequence.StandardKey.SaveAs); save_as_action.triggered.connect(self._save_session_as)
        self.export_action = QAction("Export…", self); self.export_action.setShortcut(QKeySequence("Ctrl+E")); self.export_action.triggered.connect(self._export_session)
        native_action = QAction("Native Components…", self); native_action.triggered.connect(self._show_native_components)
        quit_action = QAction("Quit", self); quit_action.setShortcut(QKeySequence.StandardKey.Quit); quit_action.triggered.connect(self.close)
        for action in (new_action, open_action, self.open_recording_action, save_action, save_as_action, self.export_action, native_action):
            self.file_menu.addAction(action)
        self.file_menu.addSeparator(); self.file_menu.addAction(quit_action)

        self.help_menu = self.menuBar().addMenu("&Help")

        documentation_action = QAction("Documentation", self)
        documentation_action.setShortcut(QKeySequence("F1"))
        documentation_action.triggered.connect(self._open_documentation)
        self.help_menu.addAction(documentation_action)

        shortcuts_action = QAction("Keyboard Shortcuts", self)
        shortcuts_action.triggered.connect(self._show_keyboard_shortcuts)
        self.help_menu.addAction(shortcuts_action)

        self.help_menu.addSeparator()

        repository_action = QAction("GitHub Repository", self)
        repository_action.triggered.connect(lambda _checked=False: self._open_external_url("https://github.com/pythoine/dodo-pad"))
        self.help_menu.addAction(repository_action)

        issue_action = QAction("Raise an Issue", self)
        issue_action.triggered.connect(lambda _checked=False: self._open_external_url("https://github.com/pythoine/dodo-pad/issues/new"))
        self.help_menu.addAction(issue_action)

        self.help_menu.addSeparator()

        about_action = QAction("About DoDo Pad", self)
        about_action.triggered.connect(self._about)
        self.help_menu.addAction(about_action)

        self.start_stop_action = QAction("Start / Stop", self)
        self.start_stop_action.setShortcut(QKeySequence("F5"))
        self.start_stop_action.triggered.connect(self._toggle_running)
        self.addAction(self.start_stop_action)

        self.record_stop_action = QAction("Record / Stop", self)
        self.record_stop_action.setShortcut(QKeySequence("Shift+F5"))
        self.record_stop_action.triggered.connect(self._toggle_recording)
        self.addAction(self.record_stop_action)

        self._shortcut_actions = [
            *(('File', action) for action in (new_action, open_action, self.open_recording_action, save_action, save_as_action, self.export_action, quit_action)),
            ('Live', self.start_stop_action),
            ('Live', self.record_stop_action),
            ('Help', documentation_action),
        ]

    def _open_external_url(self, url: str) -> None:
        QDesktopServices.openUrl(QUrl(url))

    def _documentation_path(self) -> Path:
        source_file = Path(__file__).resolve()
        candidates = [source_file.parent.parent / "README.md"]
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(Path(meipass) / "README.md")
        if getattr(sys, "frozen", False):
            base = Path(sys.executable).resolve().parent
            candidates.append(base / "README.md")
        appdir = os.environ.get("APPDIR")
        if appdir:
            appdir = Path(appdir)
            candidates.extend([
                appdir / "usr" / "share" / "doc" / "dodo-pad" / "README.md",
                appdir / "usr" / "share" / "dodo-pad" / "README.md",
                appdir / "README.md",
            ])
        for candidate in candidates:
            if candidate.is_file():
                return candidate
        return candidates[0]

    def _open_documentation(self) -> None:
        documentation = self._documentation_path()
        if not documentation.is_file():
            QMessageBox.warning(self, "Documentation Not Found", f"The public README.md could not be found:\n{documentation}")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(documentation)))

    def _show_keyboard_shortcuts(self) -> None:
        if self._shortcuts_dialog is not None:
            self._shortcuts_dialog.show(); self._shortcuts_dialog.raise_(); self._shortcuts_dialog.activateWindow(); return

        dialog = QDialog(self)
        dialog.setObjectName("keyboardShortcutsDialog")
        dialog.setWindowTitle(f"Keyboard Shortcuts — {APP_NAME}")
        dialog.setWindowIcon(self.windowIcon())
        dialog.setModal(False)
        dialog.resize(700, 560)

        outer = QVBoxLayout(dialog)
        filter_row = QHBoxLayout()
        search = QLineEdit(dialog)
        search.setPlaceholderText("Search commands or shortcuts")
        search.setClearButtonEnabled(True)
        search.setAccessibleName("Search keyboard shortcuts")
        category = CleanComboBox(dialog)
        category.setObjectName("keyboardShortcutsMenu")
        category.setAccessibleName("Shortcut menu")
        category.addItems(["All", "File", "Live", "Help"])
        filter_row.addWidget(search, 1)
        filter_row.addWidget(QLabel("Menu:", dialog))
        filter_row.addWidget(category)
        outer.addLayout(filter_row)

        rows: list[tuple[str, str, str]] = []
        for menu_name, action in self._shortcut_actions:
            shortcut = action.shortcut().toString(QKeySequence.SequenceFormat.NativeText).strip()
            label = action.text().replace("&", "").replace("…", "").strip()
            if shortcut and label:
                rows.append((menu_name, label, shortcut))
        rows.sort(key=lambda row: row[1].casefold())

        table = QTableWidget(len(rows), 2, dialog)
        table.setAlternatingRowColors(True)
        table.setHorizontalHeaderLabels(["Command", "Shortcut"])
        table.horizontalHeader().setStretchLastSection(True)
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        for row_index, (_menu_name, label, shortcut) in enumerate(rows):
            table.setItem(row_index, 0, QTableWidgetItem(label))
            table.setItem(row_index, 1, QTableWidgetItem(shortcut))
        table.resizeColumnsToContents()
        outer.addWidget(table, 1)

        no_matches = QLabel("No matching shortcuts.", dialog)
        no_matches.setAlignment(Qt.AlignmentFlag.AlignCenter)
        no_matches.hide()
        outer.addWidget(no_matches)

        def apply_filter() -> None:
            query = search.text().strip().casefold()
            selected = category.currentText()
            any_visible = False
            for row_index, (menu_name, label, shortcut) in enumerate(rows):
                visible = (selected == "All" or selected == menu_name) and (not query or query in label.casefold() or query in shortcut.casefold())
                table.setRowHidden(row_index, not visible)
                any_visible = any_visible or visible
            table.setVisible(any_visible)
            no_matches.setVisible(not any_visible)

        search.textChanged.connect(apply_filter)
        category.currentTextChanged.connect(apply_filter)
        apply_filter()

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok, dialog)
        buttons.accepted.connect(dialog.close)
        outer.addWidget(buttons)

        dialog.finished.connect(lambda _result: setattr(self, "_shortcuts_dialog", None))
        self._shortcuts_dialog = dialog
        dialog.show(); dialog.raise_(); dialog.activateWindow(); search.setFocus(Qt.FocusReason.ShortcutFocusReason)

    def _build_ui(self) -> None:
        central = QWidget(self)
        outer = QVBoxLayout(central); outer.setContentsMargins(22, 18, 22, 18); outer.setSpacing(14)
        header = QHBoxLayout()
        logo = QLabel(); logo.setPixmap(self._icon.pixmap(64, 64))
        title_box = QVBoxLayout(); title = QLabel(APP_NAME); title.setStyleSheet("font-size: 26px; font-weight: 700;")
        subtitle = QLabel("Live pitch detection + visualisation + recording + offline transcription"); subtitle.setStyleSheet("color:#aeb4bd;")
        title_box.addWidget(title); title_box.addWidget(subtitle); header.addWidget(logo); header.addLayout(title_box); header.addStretch(1); outer.addLayout(header)

        self.tabs = QTabWidget(); outer.addWidget(self.tabs, 1)
        self.tabs.addTab(self._build_live_tab(), "Live")
        self.tabs.addTab(self._build_session_tab(), "Session")
        self.setCentralWidget(central)

    def _build_live_tab(self) -> QWidget:
        page = QWidget(); layout = QVBoxLayout(page); layout.setContentsMargins(0, 12, 0, 0); layout.setSpacing(14)
        io = QFrame(objectName="card"); row = QHBoxLayout(io); row.setContentsMargins(15,13,15,13)
        row.addWidget(QLabel("Input:")); self.input_combo = CleanComboBox(); self.input_combo.setMinimumWidth(250); self.input_combo.currentIndexChanged.connect(self._input_changed); row.addWidget(self.input_combo,1)
        row.addWidget(QLabel("Output:")); self.output_combo = CleanComboBox(); self.output_combo.setMinimumWidth(250); self.output_combo.currentIndexChanged.connect(self._output_changed); row.addWidget(self.output_combo,1)
        self.start_button = QPushButton("Start"); self.start_button.clicked.connect(self._toggle_running); row.addWidget(self.start_button)
        self.record_button = QPushButton("Record"); self.record_button.clicked.connect(self._toggle_recording); self.record_button.setEnabled(False); row.addWidget(self.record_button)
        layout.addWidget(io)

        monitor = QFrame(objectName="card"); form = QFormLayout(monitor); form.setContentsMargins(15,13,15,13)
        self.monitor_slider = QSlider(Qt.Orientation.Horizontal); self.monitor_slider.setRange(0,100); self.monitor_slider.setValue(100); self.monitor_slider.valueChanged.connect(self._send_monitor)
        form.addRow("Monitor", self.monitor_slider); layout.addWidget(monitor)

        centre = QHBoxLayout(); centre.setSpacing(14)
        card = QFrame(objectName="card"); card.setMinimumHeight(330); c = QVBoxLayout(card); c.setContentsMargins(22,22,22,22); c.setSpacing(8)
        cap = QLabel("DETECTED PITCH", objectName="muted"); cap.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.note_label = QLabel("—", objectName="note"); self.note_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pitch_label = QLabel("No stable pitch", objectName="pitch"); self.pitch_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cents_label = QLabel(" "); self.cents_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.confidence_label = QLabel("Confidence —"); self.confidence_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for w in (cap,self.note_label,self.pitch_label,self.cents_label,self.confidence_label): c.addWidget(w)
        c.addStretch(1); centre.addWidget(card,1)

        visual_card = QFrame(objectName="card"); visual_card.setMinimumHeight(430); visual_layout = QVBoxLayout(visual_card); visual_layout.setContentsMargins(14,14,14,14); visual_layout.setSpacing(8)
        visual_header = QHBoxLayout(); visual_header.addWidget(QLabel("LIVE VISUALISATION", objectName="muted")); visual_header.addStretch(1)
        self.visual_mode_combo = CleanComboBox(); self.visual_mode_combo.addItems(LiveVisualiser.MODES); self.visual_mode_combo.currentTextChanged.connect(self._visual_mode_changed); visual_header.addWidget(self.visual_mode_combo)
        visual_layout.addLayout(visual_header)
        self.visualizer = LiveVisualiser(); visual_layout.addWidget(self.visualizer,1)
        centre.addWidget(visual_card,2)
        layout.addLayout(centre,1)

        meters = QFrame(objectName="card"); mf = QFormLayout(meters); mf.setContentsMargins(15,13,15,13)
        self.level_meter = QProgressBar(); self.level_meter.setRange(0,60); self.level_meter.setValue(0); self.level_meter.setFormat("Input — dBFS"); mf.addRow("Level", self.level_meter)
        self.xrun_label = QLabel("0"); mf.addRow("XRuns", self.xrun_label)
        self.output_status_label = QLabel("Not connected"); mf.addRow("Playback output", self.output_status_label)
        self.recording_label = QLabel("Not recording"); mf.addRow("Recording", self.recording_label)
        layout.addWidget(meters)
        return page

    def _build_session_tab(self) -> QWidget:
        page = QWidget(); layout = QVBoxLayout(page); layout.setContentsMargins(0,12,0,0); layout.setSpacing(14)
        actions = QFrame(objectName="card"); row=QHBoxLayout(actions); row.setContentsMargins(15,13,15,13)
        self.open_recording_button=QPushButton("Open Recording…"); self.open_recording_button.clicked.connect(self._open_recording); row.addWidget(self.open_recording_button)
        self.cancel_offline_button=QPushButton("Cancel Analysis"); self.cancel_offline_button.clicked.connect(self._offline.cancel); self.cancel_offline_button.setEnabled(False); row.addWidget(self.cancel_offline_button)
        self.export_button=QPushButton("Export…"); self.export_button.clicked.connect(self._export_session); self.export_button.setEnabled(False); row.addWidget(self.export_button)
        self.cancel_export_button=QPushButton("Cancel Export"); self.cancel_export_button.clicked.connect(self._export.cancel); self.cancel_export_button.setEnabled(False); row.addWidget(self.cancel_export_button)
        row.addStretch(1); layout.addWidget(actions)

        playback = QFrame(objectName="card"); prow = QHBoxLayout(playback); prow.setContentsMargins(15,13,15,13)
        prow.addWidget(QLabel("Recording"))
        self.play_button=QPushButton("Play"); self.play_button.clicked.connect(self._play_recording); prow.addWidget(self.play_button)
        self.pause_button=QPushButton("Pause"); self.pause_button.clicked.connect(self._playback.pause); prow.addWidget(self.pause_button)
        self.stop_playback_button=QPushButton("Stop"); self.stop_playback_button.clicked.connect(self._playback.stop); prow.addWidget(self.stop_playback_button)
        self.playback_slider=QSlider(Qt.Orientation.Horizontal); self.playback_slider.setRange(0,0); self.playback_slider.sliderReleased.connect(self._seek_playback); prow.addWidget(self.playback_slider,1)
        self.playback_time_label=QLabel("0:00 / 0:00"); prow.addWidget(self.playback_time_label)
        layout.addWidget(playback)

        self.offline_progress=QProgressBar(); self.offline_progress.setRange(0,100); self.offline_progress.setFormat("Analysing…"); self.offline_progress.setVisible(False); layout.addWidget(self.offline_progress)
        self.export_progress=QProgressBar(); self.export_progress.setRange(0,100); self.export_progress.setFormat("Exporting…"); self.export_progress.setVisible(False); layout.addWidget(self.export_progress)
        self.event_table=QTableWidget(0,5); self.event_table.setHorizontalHeaderLabels(["Start","End","Note","MIDI","Confidence"]); self.event_table.verticalHeader().setVisible(False); self.event_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers); self.event_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows); self.event_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch); layout.addWidget(self.event_table,1)
        self.session_status=QLabel("New unsaved session",objectName="muted"); layout.addWidget(self.session_status)
        return page

    def _start_engine(self, *, offer_build: bool = False) -> None:
        if self._engine_connected:
            return
        try:
            self._engine.start()
            self._engine_connected = True
            self.start_button.setEnabled(True)
            self.input_combo.setEnabled(True)
            self.output_combo.setEnabled(True)
            self._send_monitor()
            self.statusBar().showMessage("Audio engine ready")
        except EngineError as exc:
            self._engine_connected = False
            self.statusBar().showMessage("Audio engine unavailable — offline analysis remains available")
            self.start_button.setEnabled(False)
            self.record_button.setEnabled(False)
            self.input_combo.setEnabled(False)
            self.output_combo.setEnabled(False)
            if offer_build and EngineClient._engine_path() is None:
                QTimer.singleShot(0, self._offer_native_build)
            else:
                QMessageBox.warning(self, "DoDo Pad", str(exc))

    @Slot()
    def _show_native_components(self) -> None:
        if self._native_dialog is None:
            self._native_dialog = NativeComponentsDialog(self._native_builder, self)
            self._native_dialog.finished.connect(self._native_dialog_closed)
        self._native_dialog.refresh()
        self._native_dialog.show()
        self._native_dialog.raise_()
        self._native_dialog.activateWindow()

    @Slot(int)
    def _native_dialog_closed(self, _result: int) -> None:
        dialog = self._native_dialog
        self._native_dialog = None
        if dialog is not None:
            dialog.deleteLater()

    @Slot()
    def _offer_native_build(self) -> None:
        missing = self._native_builder.missing_dependencies()
        if missing:
            QMessageBox.warning(
                self,
                "DoDo Pad",
                "Native audio components are not available and cannot be built yet.\n\nMissing: "
                + ", ".join(missing),
            )
            return
        answer = QMessageBox.question(
            self,
            "Prepare DoDo Pad Audio",
            "DoDo Pad needs to build its native audio components once. "
            "They will be stored in your XDG cache and reused until the native code changes.\n\nBuild them now?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._native_builder.build()

    @Slot(str)
    def _native_build_started(self, _build_dir: str) -> None:
        self.statusBar().showMessage("Building native audio components…")

    @Slot(str)
    def _native_build_succeeded(self, _build_dir: str) -> None:
        self.statusBar().showMessage("Native audio components ready")
        self._engine.stop()
        self._start_engine(offer_build=False)
        self._update_controls()
        if self._pending_routed_recording is not None:
            source = self._pending_routed_recording
            self._pending_routed_recording = None
            QTimer.singleShot(0, lambda source=source: self._open_recording_path(source))

    @Slot(str, str)
    def _native_build_failed(self, message: str, details: str) -> None:
        self.statusBar().showMessage("Native audio component build failed")
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("DoDo Pad")
        box.setText(message)
        if details:
            box.setDetailedText(details)
        box.exec()

    def _session_audio_path(self) -> Path | None:
        path = self._session.root / "audio" / "original.wav"
        return path if path.is_file() else None

    def _refresh_playback(self) -> None:
        self._playback.set_source(self._session_audio_path())
        self.playback_slider.setValue(0)
        self.playback_time_label.setText("0:00 / 0:00")
        self._update_controls()

    @Slot()
    def _play_recording(self) -> None:
        if self._session_audio_path() is None:
            return
        if self._running and self._engine_connected:
            try:
                self._engine.send({"cmd":"stop"})
            except EngineError:
                pass
        if self._playback.duration > 0 and self._playback.position >= self._playback.duration:
            self._playback.seek(0)
        self._playback.play()

    @Slot()
    def _seek_playback(self) -> None:
        self._playback.seek(self.playback_slider.value())

    @Slot(int)
    def _on_playback_position(self, position: int) -> None:
        if not self.playback_slider.isSliderDown():
            self.playback_slider.setValue(max(0, int(position)))
        self.playback_time_label.setText(f"{format_msec(position)} / {format_msec(self._playback.duration)}")

    @Slot(int)
    def _on_playback_duration(self, duration: int) -> None:
        self.playback_slider.setRange(0, max(0, int(duration)))
        self.playback_time_label.setText(f"{format_msec(self._playback.position)} / {format_msec(duration)}")

    @Slot(str)
    def _on_playback_state(self, state: str) -> None:
        self.play_button.setText("Playing…" if state == "playing" else "Play")
        self._update_controls()

    @Slot(str)
    def _on_playback_error(self, message: str) -> None:
        QMessageBox.warning(self, "DoDo Pad Playback", message)

    def _current_settings(self) -> dict:
        output_pair = self.output_combo.currentData() if self.output_combo.count() else None
        return {"audio_settings": {
            "monitor_gain": self.monitor_slider.value()/100.0,
            "input_port": str(self.input_combo.currentData() or ""),
            "output_left": str(output_pair[0]) if output_pair else "",
            "output_right": str(output_pair[1]) if output_pair else "",
        }}


    @Slot(str)
    def _visual_mode_changed(self, mode: str) -> None:
        self.visualizer.set_mode(mode)

    def _send_monitor(self) -> None:
        if self._engine_connected:
            try: self._engine.send({"cmd":"set_monitor","gain":f"{self.monitor_slider.value()/100.0:.3f}"})
            except EngineError: pass

    @Slot()
    def _toggle_running(self) -> None:
        if not self._engine_connected: return
        try: self._engine.send({"cmd":"stop" if self._running else "start"})
        except EngineError as exc: QMessageBox.warning(self,"DoDo Pad",str(exc))

    @Slot()
    def _input_changed(self) -> None:
        if self._engine_connected and self.input_combo.currentData():
            self._engine.send({"cmd":"set_input","port":str(self.input_combo.currentData())})

    @Slot()
    def _output_changed(self) -> None:
        pair=self.output_combo.currentData()
        if self._engine_connected and pair:
            self._engine.send({"cmd":"set_output","left":pair[0],"right":pair[1]})

    @Slot(dict)
    def _on_engine_message(self, message: dict) -> None:
        kind=message.get("type")
        if kind=="hello": self._sample_rate=int(message.get("sample_rate",48000))
        elif kind=="ports":
            current_in=self.input_combo.currentData(); self.input_combo.blockSignals(True); self.input_combo.clear()
            for port in message.get("ports",[]): self.input_combo.addItem(str(port).split(":",1)[0],str(port))
            self.input_combo.blockSignals(False)
            pairs=pair_playback_ports([str(p) for p in message.get("playback_ports",[])])
            self.output_combo.blockSignals(True); self.output_combo.clear()
            for label,left,right in pairs: self.output_combo.addItem(label,(left,right))
            self.output_combo.blockSignals(False)
            if self.input_combo.count(): self._input_changed()
            if self.output_combo.count(): self._output_changed()
        elif kind=="state":
            self._running=bool(message.get("running")); self.start_button.setText("Stop" if self._running else "Start"); self.visualizer.set_active(self._running); self._update_controls()
        elif kind=="pitch": self._handle_pitch(message)
        elif kind=="recording": self._handle_recording(message)
        elif kind=="recording_error": QMessageBox.warning(self,"DoDo Pad Recording",str(message.get("message","Recording failed")))
        elif kind=="output_connection": self.output_status_label.setText("Connected" if message.get("connected") else "Not connected")
        elif kind=="error": self.statusBar().showMessage(str(message.get("message","Audio engine error")))

    def _handle_pitch(self, m: dict) -> None:
        db=float(m.get("level_db",-60)); value=max(0,min(60,int(db+60))); self.level_meter.setValue(value); self.level_meter.setFormat(f"{db:.1f} dBFS"); self.xrun_label.setText(str(m.get("xruns",0)))
        self.visualizer.set_frame(m.get("waveform", []), m.get("spectrum", []), level_db=db, hz=float(m.get("hz",0)), voiced=bool(m.get("voiced")), confidence=float(m.get("confidence",0)))
        if m.get("voiced"):
            self.note_label.setText(str(m.get("note","—"))); self.pitch_label.setText(f"{float(m.get('hz',0)):.1f} Hz"); cents=float(m.get("cents",0)); self.cents_label.setText(f"{cents:+.0f} cents"); self.confidence_label.setText(f"Confidence {float(m.get('confidence',0))*100:.0f}%")
        else:
            raw=float(m.get("raw_hz",0)); conf=float(m.get("raw_confidence",0)); self.note_label.setText("—"); self.pitch_label.setText(f"Acquiring {raw:.1f} Hz" if raw>0 else "No stable pitch"); self.cents_label.setText(" "); self.confidence_label.setText(f"Raw confidence {conf*100:.0f}%" if raw>0 else "Confidence —")
        if self._recording and self._pending_session is not None: self._pending_session.ingest_pitch(m)
        self._last_recording_frames=int(m.get("recording_frames",self._last_recording_frames))

    def _handle_recording(self, m: dict) -> None:
        active=bool(m.get("recording")); self._recording=active; self._last_recording_frames=int(m.get("frames",0)); self.record_button.setText("Stop Recording" if active else "Record")
        self.recording_label.setText(f"Recording — {self._last_recording_frames/self._sample_rate:.1f}s" if active else "Not recording")
        if not active and self._pending_session is not None:
            pending=self._pending_session; self._pending_session=None; pending.finish_recording(self._last_recording_frames); self._playback.stop(); old=self._session; self._session=pending; old.close(); self._refresh_table(); self._refresh_playback(); self._update_title(); self.tabs.setCurrentIndex(1); self.statusBar().showMessage("Recording ready — press Play to listen")
        self._update_controls()

    @Slot()
    def _toggle_recording(self) -> None:
        if not self._engine_connected or not self._running: return
        if self._recording:
            self._engine.send({"cmd":"stop_recording"}); return
        self._playback.stop()
        pending=SessionWorkspace(__version__); pending.saved_path=self._session.saved_path; pending.created_at=self._session.created_at; pending.begin_recording(sample_rate=self._sample_rate,settings=self._current_settings()); pending.write_metadata(); self._pending_session=pending
        self._engine.send({"cmd":"start_recording","directory":str(pending.root)})

    def _confirm_session_change(self) -> bool:
        if not self._session.dirty: return True
        result=QMessageBox.question(self,"Unsaved Session","Save changes to the current session?",QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Save)
        if result==QMessageBox.StandardButton.Cancel: return False
        if result==QMessageBox.StandardButton.Save: return self._save_session()
        return True

    @Slot()
    def _new_session(self) -> None:
        if self._recording or not self._confirm_session_change(): return
        self._playback.stop(); self._session.reset(); self._refresh_table(); self._refresh_playback(); self._update_title(); self.session_status.setText("New unsaved session")

    @Slot()
    def _open_session(self) -> None:
        if self._recording or not self._confirm_session_change(): return
        selected=QFileDialog.getExistingDirectory(self,"Open DoDo Pad Session")
        if not selected: return
        try: loaded=SessionWorkspace.load(Path(selected),__version__)
        except Exception as exc: QMessageBox.warning(self,"DoDo Pad",f"Could not open session.\n\n{exc}"); return
        self._playback.stop(); old=self._session; self._session=loaded; old.close(); self._restore_settings(); self._refresh_table(); self._refresh_playback(); self._update_title(); self.tabs.setCurrentIndex(1); self.statusBar().showMessage("Session opened")

    def _restore_settings(self) -> None:
        audio=dict(self._session.settings.get("audio_settings",{})); self.monitor_slider.setValue(round(float(audio.get("monitor_gain",1.0))*100)); self._send_monitor()

    @Slot()
    def _save_session(self) -> bool:
        if self._recording or self._offline.busy or self._export.busy: return False
        if self._session.saved_path is None: return self._save_session_as()
        try: self._session.settings=self._current_settings(); self._session.save()
        except Exception as exc: QMessageBox.warning(self,"DoDo Pad",f"Could not save session.\n\n{exc}"); return False
        self._update_title(); return True

    @Slot()
    def _save_session_as(self) -> bool:
        if self._recording or self._offline.busy or self._export.busy: return False
        default=str(Path.home()/"Documents"/f"DoDo Session{SESSION_SUFFIX}"); selected,_=QFileDialog.getSaveFileName(self,"Save DoDo Pad Session As",default,f"DoDo Pad Session (*{SESSION_SUFFIX})")
        if not selected: return False
        try: self._session.settings=self._current_settings(); self._session.save(Path(selected))
        except Exception as exc: QMessageBox.warning(self,"DoDo Pad",f"Could not save session.\n\n{exc}"); return False
        self._update_title(); return True

    @Slot()
    def _open_recording(self) -> None:
        if self._recording or self._offline.busy or self._running: return
        selected,_=QFileDialog.getOpenFileName(self,"Open Recording",str(Path.home()),"Audio recordings (*.wav *.flac)")
        if selected:
            self._open_recording_path(Path(selected))

    def _open_recording_path(self, source: Path) -> bool:
        source = source.expanduser().resolve()
        if source.suffix.casefold() not in {".wav", ".flac"} or not source.is_file():
            QMessageBox.warning(self, "DoDo Pad", f"Unsupported recording file:\n{source}")
            return False
        if self._recording or self._offline.busy or self._running:
            return False
        if not self._confirm_session_change():
            return False
        self._playback.stop()
        pending=SessionWorkspace(__version__); pending.prepare_import(source,sample_rate=48000,settings=self._current_settings()); pending.write_metadata(); self._offline_pending_session=pending
        self.offline_progress.setValue(0); self.offline_progress.setFormat("Analysing…")
        try: self._offline.analyse(source=source,workspace=pending.root,sample_rate=48000)
        except OfflineError as exc: pending.close(); self._offline_pending_session=None; QMessageBox.warning(self,"DoDo Pad",str(exc)); return False
        self.tabs.setCurrentIndex(1)
        return True

    def open_routed_recording(self, source: Path) -> None:
        source = source.expanduser().resolve()
        if OfflineClient.tool_path() is None:
            self._pending_routed_recording = source
            if EngineClient._engine_path() is not None and not self._native_builder.running:
                QTimer.singleShot(0, self._offer_native_build)
            return
        self._open_recording_path(source)

    @Slot(dict)
    def _on_offline_progress(self,m:dict)->None:
        self.offline_progress.setValue(int(m.get("percent",0))); self.offline_progress.setFormat(str(m.get("message","Analysing")))

    @Slot(dict)
    def _on_offline_complete(self,m:dict)->None:
        if self._offline_pending_session is None: return
        pending=self._offline_pending_session; self._offline_pending_session=None; pending.apply_offline_result(m,self._current_settings()); self._playback.stop(); old=self._session; self._session=pending; old.close(); self._refresh_table(); self._refresh_playback(); self._update_title(); self.offline_progress.setValue(100); self.offline_progress.setFormat("Analysis complete"); self.statusBar().showMessage("Recording ready — press Play to listen")

    @Slot(str)
    def _on_offline_failed(self,message:str)->None:
        if self._offline_pending_session is not None: self._offline_pending_session.close(); self._offline_pending_session=None
        self.offline_progress.setFormat("Analysis failed"); QMessageBox.warning(self,"DoDo Pad Offline",message)

    @Slot()
    def _export_session(self) -> None:
        if self._export.busy: return
        try: snapshot=self._session.export_snapshot(self._current_settings())
        except Exception as exc: QMessageBox.information(self,"DoDo Pad",str(exc)); return
        dialog=ExportDialog(self)
        if dialog.exec()!=ExportDialog.DialogCode.Accepted: return
        spec=dialog.specification()
        if not spec.get("destination"): return
        destination=Path(str(spec["destination"])).expanduser()
        if destination.exists():
            ans=QMessageBox.question(self,"Replace Export?",f"{destination} already exists. Replace it?",QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
            if ans!=QMessageBox.StandardButton.Yes: return
            spec["overwrite"]=True
        self._export_temp=tempfile.TemporaryDirectory(prefix="dodo-pad-export-"); temp=Path(self._export_temp.name); snapshot_path=temp/"snapshot.json"; spec_path=temp/"spec.json"; snapshot_path.write_text(json.dumps(snapshot),encoding="utf-8"); spec_path.write_text(json.dumps(spec),encoding="utf-8")
        self.export_progress.setValue(0); self.export_progress.setFormat("Exporting…")
        try: self._export.start(snapshot_path,spec_path)
        except ExportError as exc: self._cleanup_export_temp(); QMessageBox.warning(self,"DoDo Pad Export",str(exc))

    @Slot(dict)
    def _on_export_progress(self,m:dict)->None:
        self.export_progress.setValue(int(m.get("percent",0))); self.export_progress.setFormat(str(m.get("message","Exporting")))

    @Slot(dict)
    def _on_export_complete(self,m:dict)->None:
        self.export_progress.setValue(100); self.export_progress.setFormat("Export complete"); self._cleanup_export_temp(); self.statusBar().showMessage(f"Exported: {m.get('destination','')}")

    @Slot(str)
    def _on_export_failed(self,message:str)->None:
        self.export_progress.setFormat("Export failed"); self._cleanup_export_temp(); QMessageBox.warning(self,"DoDo Pad Export",message)

    @Slot()
    def _on_export_cancelled(self)->None:
        self.export_progress.setFormat("Export cancelled"); self._cleanup_export_temp()

    def _cleanup_export_temp(self)->None:
        if self._export_temp is not None: self._export_temp.cleanup(); self._export_temp=None

    @Slot(bool)
    def _on_busy_changed(self,_busy:bool)->None:
        self.offline_progress.setVisible(self._offline.busy)
        self.export_progress.setVisible(self._export.busy)
        self._update_controls()

    def _refresh_table(self) -> None:
        self.event_table.setRowCount(len(self._session.lead_events))
        sr=max(1,self._session.sample_rate)
        for row,event in enumerate(self._session.lead_events):
            values=[f"{int(event.get('start_frame',0))/sr:.3f}",f"{int(event.get('end_frame',0))/sr:.3f}",str(event.get('note','—')),str(event.get('midi_note','—')),f"{float(event.get('confidence',0))*100:.0f}%"]
            for col,val in enumerate(values): self.event_table.setItem(row,col,QTableWidgetItem(val))
        summary=self._session.summary(); self.session_status.setText(f"{summary['lead_count']} detected notes · last {summary['last_lead']} · source {summary['source_kind']}")
        self._update_controls()

    def _update_controls(self) -> None:
        busy=self._offline.busy or self._export.busy
        self.record_button.setEnabled(self._engine_connected and self._running and not busy)
        self.open_recording_button.setEnabled(not self._running and not self._recording and not busy)
        self.open_recording_action.setEnabled(self.open_recording_button.isEnabled())
        can_export=(self._session.root/"audio"/"original.wav").is_file() and not busy and not self._recording
        self.export_button.setEnabled(can_export); self.export_action.setEnabled(can_export)
        self.cancel_offline_button.setEnabled(self._offline.busy); self.cancel_export_button.setEnabled(self._export.busy)
        can_play=self._session_audio_path() is not None and not self._recording and not self._offline.busy
        self.play_button.setEnabled(can_play)
        self.pause_button.setEnabled(can_play)
        self.stop_playback_button.setEnabled(can_play)
        self.playback_slider.setEnabled(can_play)

    def _update_title(self) -> None:
        if self._session.saved_path: name=self._session.saved_path.name.removesuffix(SESSION_SUFFIX)
        else: name="Untitled Session"
        marker=" *" if self._session.dirty else ""; self.setWindowTitle(f"{name}{marker} — {APP_NAME}")

    @Slot()
    def _about(self) -> None:
        if self._about_dialog is not None:
            self._about_dialog.show(); self._about_dialog.raise_(); self._about_dialog.activateWindow(); return

        dialog = QDialog(self)
        dialog.setWindowTitle(f"About — {APP_NAME}")
        dialog.setWindowIcon(self.windowIcon())
        dialog.setModal(False)
        dialog.setMinimumSize(640, 480)
        dialog.resize(640, 480)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(10)

        logo_label = QLabel(dialog)
        logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pixmap = QPixmap(str(Path(__file__).resolve().parent / "assets" / "dodo-pad.png"))
        if not pixmap.isNull():
            logo_label.setPixmap(pixmap.scaled(112, 112, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            layout.addWidget(logo_label)

        title = QLabel(f"<h2>{html.escape(APP_NAME)}</h2>", dialog)
        title.setTextFormat(Qt.TextFormat.RichText)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        version = QLabel(f"Version {html.escape(__version__)}", dialog)
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(version)

        tagline = QLabel("<b>Friendly. Fast. Focused.</b>", dialog)
        tagline.setTextFormat(Qt.TextFormat.RichText)
        tagline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(tagline)

        description = QLabel(
            "A playful Linux voice-to-pitch, live visualisation, recording and transcription application.",
            dialog,
        )
        description.setWordWrap(True)
        description.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(description)

        details = QLabel(dialog)
        details.setTextFormat(Qt.TextFormat.RichText)
        details.setWordWrap(True)
        details.setAlignment(Qt.AlignmentFlag.AlignCenter)
        details.setOpenExternalLinks(True)
        details.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        link_style = "color:#9cdcfe;"
        details.setText(
            f'<a style="{link_style}" href="https://github.com/pythoine/dodo-pad">'
            "https://github.com/pythoine/dodo-pad</a><br>"
            "Built with Python, PySide6 and C++17.<br><br>"
            f'Copyright © 2026 Bruno Machado (<a style="{link_style}" '
            'href="https://github.com/brunonlinespace/">brunonlinespace</a>)<br>'
            "Licensed under the GNU General Public License v3 or later."
        )
        layout.addWidget(details)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok, parent=dialog)
        buttons.accepted.connect(dialog.close)
        layout.addWidget(buttons)

        dialog.finished.connect(lambda _result: setattr(self, "_about_dialog", None))
        self._about_dialog = dialog
        dialog.show()

    def closeEvent(self,event)->None:
        if self._recording: self._engine.send({"cmd":"stop_recording"})
        if not self._confirm_session_change(): event.ignore(); return
        self._playback.stop(); self._offline.cancel(); self._export.cancel(); self._cleanup_export_temp(); self._engine.stop(); self._session.close(); event.accept()


def main(argv: list[str] | None = None) -> int:
    app=QApplication(sys.argv); app.setApplicationName(APP_NAME); window=MainWindow(); window.show()
    arguments = list(sys.argv[1:] if argv is None else argv)
    routed = [Path(arg).expanduser().resolve() for arg in arguments if not arg.startswith("-") and Path(arg).expanduser().is_file()]
    routed = [path for path in routed if path.suffix.casefold() in {".wav", ".flac"}]
    if routed:
        QTimer.singleShot(0, lambda path=routed[0]: window.open_routed_recording(path))
    return app.exec()
