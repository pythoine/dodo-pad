from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer


def format_msec(value: int) -> str:
    total = max(0, int(value)) // 1000
    minutes, seconds = divmod(total, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours:d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:d}:{seconds:02d}"


class SessionPlayback(QObject):
    """Small in-app player for the authoritative session recording."""

    position_changed = Signal(int)
    duration_changed = Signal(int)
    state_changed = Signal(str)
    error = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._audio = QAudioOutput(self)
        self._audio.setVolume(1.0)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio)
        # QtMultimedia reports these values as qlonglong.  Forward through
        # Python callables instead of connecting qlonglong signals directly to
        # Signal(int), which PySide6 rejects on affected Qt/PySide builds.
        self._player.positionChanged.connect(self._forward_position)
        self._player.durationChanged.connect(self._forward_duration)
        self._player.playbackStateChanged.connect(self._on_state)
        self._player.errorOccurred.connect(self._on_error)
        self._source: Path | None = None

    @property
    def source(self) -> Path | None:
        return self._source

    @property
    def duration(self) -> int:
        return int(self._player.duration())

    @property
    def position(self) -> int:
        return int(self._player.position())

    def set_source(self, path: Path | None) -> None:
        self.stop()
        self._source = path.resolve() if path is not None and path.is_file() else None
        if self._source is None:
            self._player.setSource(QUrl())
            self.duration_changed.emit(0)
            self.position_changed.emit(0)
            return
        self._player.setSource(QUrl.fromLocalFile(str(self._source)))

    def play(self) -> None:
        if self._source is not None:
            self._player.play()

    def pause(self) -> None:
        self._player.pause()

    def stop(self) -> None:
        self._player.stop()

    def seek(self, msec: int) -> None:
        if self._source is not None:
            self._player.setPosition(max(0, min(int(msec), self.duration)))

    def _forward_position(self, value: int) -> None:
        self.position_changed.emit(int(value))

    def _forward_duration(self, value: int) -> None:
        self.duration_changed.emit(int(value))

    def _on_state(self, state: QMediaPlayer.PlaybackState) -> None:
        names = {
            QMediaPlayer.PlaybackState.StoppedState: "stopped",
            QMediaPlayer.PlaybackState.PlayingState: "playing",
            QMediaPlayer.PlaybackState.PausedState: "paused",
        }
        self.state_changed.emit(names.get(state, "stopped"))

    def _on_error(self, _error: QMediaPlayer.Error, message: str) -> None:
        if message:
            self.error.emit(message)
