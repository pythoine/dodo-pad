from __future__ import annotations

import math
import time
from collections import deque

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget


class LiveVisualiser(QWidget):
    """XP-era media-player-inspired visualiser driven by real analysis telemetry."""

    MODES = ("Alchemy", "Bars & Waves", "Battery", "Ambience", "Spikes", "Waveform", "Mirror", "Pitch Trail", "Auto")
    _AUTO_MODES = MODES[:-1]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(360)
        self._mode = self.MODES[0]
        self._active = False
        self._waveform: list[float] = []
        self._spectrum = [0.0] * 32
        self._peaks = [0.0] * 32
        self._level_db = -60.0
        self._hz = 0.0
        self._voiced = False
        self._confidence = 0.0
        self._spectrum_history: deque[list[float]] = deque(maxlen=24)
        self._wave_history: deque[list[float]] = deque(maxlen=14)
        self._pitch_history: deque[float | None] = deque(maxlen=180)
        self._started_at = time.monotonic()
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_mode(self, mode: str) -> None:
        self._mode = mode if mode in self.MODES else self.MODES[0]
        self._started_at = time.monotonic()
        self.update()

    def set_active(self, active: bool) -> None:
        self._active = bool(active)
        if not self._active:
            self._waveform.clear()
            self._spectrum = [0.0] * 32
            self._peaks = [0.0] * 32
            self._spectrum_history.clear()
            self._wave_history.clear()
            self._pitch_history.clear()
            self._hz = 0.0
            self._voiced = False
            self._confidence = 0.0
        else:
            self._started_at = time.monotonic()
        self.update()

    def set_frame(
        self,
        waveform: object,
        spectrum: object,
        *,
        level_db: float,
        hz: float,
        voiced: bool,
        confidence: float,
    ) -> None:
        samples: list[float] = []
        if isinstance(waveform, list):
            for item in waveform[:256]:
                try:
                    sample = float(item)
                except (TypeError, ValueError):
                    continue
                if math.isfinite(sample):
                    samples.append(max(-1.0, min(1.0, sample)))
        self._waveform = samples
        if samples:
            self._wave_history.append(samples.copy())

        incoming: list[float] = []
        if isinstance(spectrum, list):
            for item in spectrum[:32]:
                try:
                    value = float(item)
                except (TypeError, ValueError):
                    value = 0.0
                incoming.append(max(0.0, min(1.0, value if math.isfinite(value) else 0.0)))
        incoming.extend([0.0] * (32 - len(incoming)))
        for index, value in enumerate(incoming[:32]):
            smoothed = self._spectrum[index] * 0.64 + value * 0.36
            self._spectrum[index] = smoothed
            self._peaks[index] = max(smoothed, self._peaks[index] - 0.018)
        self._spectrum_history.append(self._spectrum.copy())

        self._level_db = max(-120.0, min(12.0, float(level_db)))
        self._hz = max(0.0, float(hz))
        self._voiced = bool(voiced) and self._hz > 0.0
        self._confidence = max(0.0, min(1.0, float(confidence)))
        if self._voiced:
            midi = 69.0 + 12.0 * math.log2(self._hz / 440.0)
            self._pitch_history.append(midi if math.isfinite(midi) else None)
        else:
            self._pitch_history.append(None)
        self.update()

    def _tick(self) -> None:
        self._phase = (self._phase + 0.025) % (math.tau * 1000.0)
        if self._active:
            self.update()

    def _effective_mode(self) -> str:
        if self._mode != "Auto":
            return self._mode
        elapsed = max(0.0, time.monotonic() - self._started_at)
        return self._AUTO_MODES[int(elapsed // 7.0) % len(self._AUTO_MODES)]

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        painter.fillRect(rect, QColor("#05070b"))
        painter.setPen(QPen(QColor(52, 62, 77, 180), 1.0))
        painter.drawRoundedRect(rect, 8.0, 8.0)
        plot = rect.adjusted(8.0, 8.0, -8.0, -28.0)

        if not self._active:
            painter.setPen(QColor("#7d8795"))
            painter.drawText(plot, Qt.AlignmentFlag.AlignCenter, "Start live audio to enter visualisation")
            return

        mode = self._effective_mode()
        if mode in {"Waveform", "Mirror", "Pitch Trail"}:
            self._draw_grid(painter, plot)
            if mode == "Pitch Trail":
                self._draw_pitch_trail(painter, plot)
            else:
                self._draw_waveform(painter, plot, mirrored=(mode == "Mirror"))
        elif mode == "Alchemy":
            self._draw_alchemy(painter, plot)
        elif mode == "Bars & Waves":
            self._draw_bars_waves(painter, plot)
        elif mode == "Battery":
            self._draw_battery(painter, plot)
        elif mode == "Ambience":
            self._draw_ambience(painter, plot)
        elif mode == "Spikes":
            self._draw_spikes(painter, plot)

        painter.setPen(QColor(160, 170, 185, 210))
        status = mode
        if self._voiced:
            status += f"   {self._hz:.1f} Hz"
        status += f"   {self._level_db:.1f} dBFS"
        painter.drawText(rect.adjusted(12.0, 0.0, -12.0, -6.0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom, status)

    @staticmethod
    def _draw_grid(painter: QPainter, rect: QRectF) -> None:
        painter.setPen(QPen(QColor(37, 43, 50, 190), 1.0))
        for index in range(1, 8):
            x = rect.left() + rect.width() * index / 8.0
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
        for index in range(1, 4):
            y = rect.top() + rect.height() * index / 4.0
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
        painter.setPen(QPen(QColor(59, 67, 77, 210), 1.0))
        cy = rect.center().y()
        painter.drawLine(QPointF(rect.left(), cy), QPointF(rect.right(), cy))

    def _draw_waveform(self, painter: QPainter, rect: QRectF, *, mirrored: bool) -> None:
        if len(self._waveform) < 2:
            painter.setPen(QColor(125, 135, 149, 220))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "Listening…")
            return

        peak = max(abs(value) for value in self._waveform)
        visual_gain = min(8.0, max(1.0, 0.82 / max(peak, 0.001)))
        mid = rect.center().y()
        half = rect.height() * 0.44

        def make_path(values: list[float], polarity: float = 1.0) -> QPainterPath:
            path = QPainterPath()
            count = len(values)
            for index, sample in enumerate(values):
                x = rect.left() + rect.width() * index / max(1, count - 1)
                magnitude = abs(sample) if mirrored else sample
                y = mid - polarity * max(-1.0, min(1.0, magnitude * visual_gain)) * half
                if index == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)
            return path

        painter.setPen(QPen(QColor(216, 184, 95, 230), 2.0))
        painter.drawPath(make_path(self._waveform))
        if mirrored:
            painter.setPen(QPen(QColor(127, 168, 216, 220), 1.6))
            painter.drawPath(make_path(self._waveform, polarity=-1.0))

    def _draw_pitch_trail(self, painter: QPainter, rect: QRectF) -> None:
        if len(self._pitch_history) < 2:
            painter.setPen(QColor(125, 135, 149, 220))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "Listening for pitch…")
            return

        midi_min = 36.0
        midi_max = 86.0
        path = QPainterPath()
        started = False
        values = list(self._pitch_history)
        for index, midi in enumerate(values):
            if midi is None:
                started = False
                continue
            x = rect.left() + rect.width() * index / max(1, len(values) - 1)
            norm = (max(midi_min, min(midi_max, midi)) - midi_min) / (midi_max - midi_min)
            y = rect.bottom() - norm * rect.height()
            if not started:
                path.moveTo(x, y)
                started = True
            else:
                path.lineTo(x, y)

        painter.setPen(QPen(QColor(216, 184, 95, 235), 2.2))
        painter.drawPath(path)

    def _energy(self, start: int, end: int) -> float:
        values = self._spectrum[start:end]
        return sum(values) / max(1, len(values))

    def _draw_alchemy(self, painter: QPainter, rect: QRectF) -> None:
        centre = rect.center()
        base = min(rect.width(), rect.height()) * 0.28
        energy = max(0.08, self._energy(0, 32))
        for layer in range(5, -1, -1):
            alpha = 28 + (5 - layer) * 20
            hue = (205 + layer * 38 + int(self._phase * 14)) % 360
            colour = QColor.fromHsv(hue, 190, 245, alpha)
            painter.setPen(QPen(colour, 1.2 + (5 - layer) * 0.22))
            path = QPainterPath()
            points = 96
            rotation = self._phase * (0.28 + layer * 0.04) + layer * 0.7
            for i in range(points + 1):
                a = math.tau * i / points
                band = self._spectrum[(i * 32 // points + layer * 3) % 32]
                r = base * (0.56 + layer * 0.085 + band * (0.55 + energy * 0.8))
                wobble = 1.0 + 0.13 * math.sin(a * (3 + layer % 3) + self._phase * 2.1)
                x = centre.x() + math.cos(a + rotation) * r * wobble
                y = centre.y() + math.sin(a * 1.37 - rotation * 0.55) * r * 0.78
                if i == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)
            painter.drawPath(path)

        spokes = 16
        for i in range(spokes):
            a = math.tau * i / spokes + self._phase * 0.35
            value = self._spectrum[(i * 2) % 32]
            inner = base * 0.18
            outer = base * (0.7 + value * 1.5)
            painter.setPen(QPen(QColor(220, 180, 80, 70 + int(value * 140)), 1.2))
            painter.drawLine(
                QPointF(centre.x() + math.cos(a) * inner, centre.y() + math.sin(a) * inner),
                QPointF(centre.x() + math.cos(a) * outer, centre.y() + math.sin(a) * outer),
            )

    def _draw_bars_waves(self, painter: QPainter, rect: QRectF) -> None:
        history = list(self._spectrum_history)
        if not history:
            return
        horizon = rect.top() + rect.height() * 0.18
        baseline = rect.bottom() - 8.0
        for depth, frame in enumerate(reversed(history[-14:])):
            z = depth / 14.0
            y_base = baseline - z * rect.height() * 0.62
            scale = 1.0 - z * 0.55
            alpha = max(20, int(150 * (1.0 - z)))
            path = QPainterPath()
            for i, value in enumerate(frame):
                x0 = rect.center().x() + (rect.left() + rect.width() * i / 31.0 - rect.center().x()) * scale
                y = y_base - value * rect.height() * 0.28 * scale
                if i == 0:
                    path.moveTo(x0, y)
                else:
                    path.lineTo(x0, y)
            painter.setPen(QPen(QColor(70, 170, 235, alpha), 1.0 + (1.0 - z) * 0.8))
            painter.drawPath(path)

        width = rect.width() / 32.0
        for i, value in enumerate(self._spectrum):
            x = rect.left() + i * width + width * 0.16
            h = max(2.0, value * rect.height() * 0.58)
            hue = int(195 + (i / 31.0) * 85) % 360
            painter.fillRect(QRectF(x, baseline - h, width * 0.68, h), QColor.fromHsv(hue, 210, 240, 210))
            peak_y = baseline - self._peaks[i] * rect.height() * 0.58
            painter.fillRect(QRectF(x, peak_y, width * 0.68, 2.0), QColor(240, 220, 120, 210))
        painter.setPen(QPen(QColor(90, 130, 180, 70), 1.0))
        painter.drawLine(QPointF(rect.left(), horizon), QPointF(rect.right(), horizon))

    def _draw_battery(self, painter: QPainter, rect: QRectF) -> None:
        centre = rect.center()
        radius = min(rect.width(), rect.height()) * 0.36
        bass = self._energy(0, 8)
        mids = self._energy(8, 21)
        treble = self._energy(21, 32)
        arms = 12
        for ring in range(5, 0, -1):
            points: list[QPointF] = []
            rotation = self._phase * (0.22 + ring * 0.035) * (-1 if ring % 2 else 1)
            for i in range(arms * 2):
                a = math.tau * i / (arms * 2) + rotation
                band = self._spectrum[(i * 32 // (arms * 2) + ring * 2) % 32]
                pulse = bass * 0.28 + mids * 0.18 + treble * 0.1
                rr = radius * (ring / 5.0) * (0.55 + band * 0.85 + pulse)
                if i % 2:
                    rr *= 0.52 + treble * 0.35
                points.append(QPointF(centre.x() + math.cos(a) * rr, centre.y() + math.sin(a) * rr))
            colour = QColor.fromHsv((ring * 58 + int(self._phase * 20)) % 360, 210, 245, 55 + ring * 25)
            painter.setPen(QPen(colour, 1.2 + ring * 0.28))
            painter.drawPolygon(QPolygonF(points))
        core = radius * (0.08 + bass * 0.22)
        painter.setPen(QPen(QColor(245, 225, 130, 210), 2.0))
        painter.drawEllipse(centre, core, core)

    def _draw_ambience(self, painter: QPainter, rect: QRectF) -> None:
        centre = rect.center()
        bass = self._energy(0, 10)
        mids = self._energy(10, 22)
        for i in range(84):
            band = self._spectrum[i % 32]
            ring = 0.10 + ((i * 37) % 100) / 100.0 * 0.90
            angle = (i * 2.3999632297) + self._phase * (0.16 + (i % 7) * 0.012)
            swirl = angle + math.sin(self._phase * 0.7 + i * 0.31) * (0.45 + mids)
            rx = rect.width() * 0.46 * ring * (0.65 + bass * 0.35)
            ry = rect.height() * 0.44 * ring
            x = centre.x() + math.cos(swirl) * rx
            y = centre.y() + math.sin(swirl * 1.08) * ry
            size = 1.5 + band * 8.0 + ((i * 11) % 4)
            hue = (185 + i * 5 + int(self._phase * 10)) % 360
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor.fromHsv(hue, 160, 245, 45 + int(band * 150)))
            painter.drawEllipse(QPointF(x, y), size, size)

        if self._waveform:
            path = QPainterPath()
            for i, sample in enumerate(self._waveform):
                a = math.tau * i / max(1, len(self._waveform) - 1) + self._phase * 0.12
                r = min(rect.width(), rect.height()) * (0.16 + abs(sample) * 0.12)
                p = QPointF(centre.x() + math.cos(a) * r, centre.y() + math.sin(a) * r)
                if i == 0:
                    path.moveTo(p)
                else:
                    path.lineTo(p)
            painter.setPen(QPen(QColor(115, 195, 230, 130), 1.5))
            painter.drawPath(path)

    def _draw_spikes(self, painter: QPainter, rect: QRectF) -> None:
        centre = rect.center()
        base = min(rect.width(), rect.height()) * 0.10
        reach = min(rect.width(), rect.height()) * 0.38
        rotations = (self._phase * 0.16, -self._phase * 0.11 + 0.24)
        for layer, rotation in enumerate(rotations):
            for i, value in enumerate(self._spectrum):
                a = math.tau * i / 32.0 + rotation
                inner = base * (1.0 + 0.18 * math.sin(self._phase + i))
                outer = inner + reach * (0.06 + value * (0.95 if layer == 0 else 0.62))
                colour = QColor.fromHsv((15 + i * 7 + layer * 120) % 360, 210, 245, 85 + int(value * 150))
                painter.setPen(QPen(colour, 1.2 + value * 2.6))
                painter.drawLine(
                    QPointF(centre.x() + math.cos(a) * inner, centre.y() + math.sin(a) * inner),
                    QPointF(centre.x() + math.cos(a) * outer, centre.y() + math.sin(a) * outer),
                )
        painter.setPen(QPen(QColor(220, 190, 100, 150), 1.5))
        painter.drawEllipse(centre, base, base)
