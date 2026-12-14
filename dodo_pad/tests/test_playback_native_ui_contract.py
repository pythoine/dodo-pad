from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "dodo_pad"


def main() -> None:
    app = (PACKAGE / "app.py").read_text(encoding="utf-8")
    playback = (PACKAGE / "playback.py").read_text(encoding="utf-8")
    native_ui = (PACKAGE / "native_components.py").read_text(encoding="utf-8")

    # Session playback is in-app and points at the authoritative audio file.
    assert "QMediaPlayer" in playback
    assert "QAudioOutput" in playback
    assert ".positionChanged.connect(self._forward_position)" in playback
    assert ".durationChanged.connect(self._forward_duration)" in playback
    assert ".positionChanged.connect(self.position_changed)" not in playback
    assert ".durationChanged.connect(self.duration_changed)" not in playback
    assert "audio\" / \"original.wav" in app
    for label in ('QPushButton("Play")', 'QPushButton("Pause")', 'QPushButton("Stop")'):
        assert label in app
    assert "Recording ready — press Play to listen" in app
    assert 'self._engine.send({"cmd":"stop"})' in app

    # Operation progress bars are not idle separators: they exist only while busy.
    assert 'self.offline_progress.setVisible(False)' in app
    assert 'self.export_progress.setVisible(False)' in app
    assert 'self.offline_progress.setVisible(self._offline.busy)' in app
    assert 'self.export_progress.setVisible(self._export.busy)' in app

    # Native compilation is automatic/graphical when needed, caches outside source,
    # and remains inspectable/rebuildable from File → Native Components.
    assert 'native_action = QAction("Native Components…", self)' in app
    assert 'self.export_action, native_action' in app
    assert 'self.help_menu.addAction(native_action)' not in app
    assert "NativeComponentsDialog" in app
    assert "NativeBuilder" in app
    assert "Prepare DoDo Pad Audio" in app
    assert "XDG cache" in app
    assert "QProcess" in native_ui
    assert "build-native.sh" in native_ui
    assert "native_cache_dir" in native_ui
    assert '"--build-dir", str(self._build_dir)' in native_ui
    assert "QFormLayout" in native_ui
    assert "QPlainTextEdit" in native_ui
    assert "XDG build cache" in native_ui

    # Combo boxes use the app-painted chevron instead of the platform arrow glyph.
    assert "class CleanComboBox(QComboBox)" in app
    assert "QComboBox::down-arrow { image: none" in app
    assert "self.input_combo = CleanComboBox()" in app
    assert "self.output_combo = CleanComboBox()" in app
    assert "self.visual_mode_combo = CleanComboBox()" in app


if __name__ == "__main__":
    main()
