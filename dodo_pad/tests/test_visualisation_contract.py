from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "dodo_pad"


def main() -> None:
    app = (PACKAGE / "app.py").read_text(encoding="utf-8")
    visualizer = (PACKAGE / "visualizer.py").read_text(encoding="utf-8")
    engine = (PACKAGE / "native" / "engine" / "main.cpp").read_text(encoding="utf-8")

    # Real waveform and spectrum telemetry are produced only by the existing analysis worker.
    assert "constexpr std::size_t kVisualSamples = 64" in engine
    assert "constexpr std::size_t kSpectrumBands = 32" in engine
    assert r'\"waveform\":[' in engine
    assert r'\"spectrum\":[' in engine
    assert "send_pitch(stable, db, hz, confidence, frame, in->data)" in engine
    callback = engine[engine.index("int process("):engine.index("int xrun()")]
    assert "spectrum" not in callback
    assert "waveform" not in callback

    # The GUI exposes the XP-era-inspired preset family and consumes real frequency bands.
    assert "class LiveVisualiser" in visualizer
    assert 'MODES = ("Alchemy", "Bars & Waves", "Battery", "Ambience", "Spikes", "Waveform", "Mirror", "Pitch Trail", "Auto")' in visualizer
    for renderer in ("_draw_alchemy", "_draw_bars_waves", "_draw_battery", "_draw_ambience", "_draw_spikes", "_draw_waveform", "_draw_pitch_trail"):
        assert renderer in visualizer
    assert "QTimer" in visualizer
    assert "self.visualizer = LiveVisualiser()" in app
    assert "self.visual_mode_combo.addItems(LiveVisualiser.MODES)" in app
    assert 'm.get("waveform", [])' in app
    assert 'm.get("spectrum", [])' in app
    assert "self.visualizer.set_active(self._running)" in app
    assert "QLabel { background: transparent; border: none; }" in app
    assert "_AUTO_MODES = MODES[:-1]" in visualizer


if __name__ == "__main__":
    main()
