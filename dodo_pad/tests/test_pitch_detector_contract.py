from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    live = (ROOT / "dodo_pad" / "native" / "engine" / "main.cpp").read_text(encoding="utf-8")
    offline = (ROOT / "dodo_pad" / "native" / "offline" / "offline_processor.cpp").read_text(encoding="utf-8")

    assert 'new_aubio_pitch("yinfast"' in live
    assert 'new_aubio_pitch("yinfast"' in offline
    assert 'new_aubio_pitch("yinfft"' not in live
    assert 'new_aubio_pitch("yinfft"' not in offline

    # Keep the established analysis geometry and detector tuning unchanged.
    assert "kWinSize = 4096" in live
    assert "kHopSize = 512" in live
    assert "aubio_pitch_set_tolerance(pitch, 0.30f)" in live
    assert "kAnalysisWin=8192" in offline or "kAnalysisWin = 8192" in offline
    assert "kAnalysisHop=512" in offline or "kAnalysisHop = 512" in offline
    assert "aubio_pitch_set_tolerance(pitch,0.30f)" in offline or "aubio_pitch_set_tolerance(pitch, 0.30f)" in offline


if __name__ == "__main__":
    main()
