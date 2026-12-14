import tempfile
from pathlib import Path
from dodo_pad.export_worker import write_midi
from dodo_pad.session import SessionWorkspace


def main() -> None:
    s = SessionWorkspace("0.1.4")
    try:
        (s.root / "audio" / "original.wav").write_bytes(b"audio")
        s.sample_rate = 48000
        s.recorded_frames = 48000
        s.lead_events = [{"start_frame": 0, "end_frame": 24000, "note": "D4", "midi_note": 62, "confidence": .9}]
        snap = s.export_snapshot()
        assert "harmony_events" not in snap
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "lead.mid"
            write_midi(snap, out)
            data = out.read_bytes()
            assert data.startswith(b"MThd")
            assert bytes([0x90, 62, 100]) in data
    finally:
        s.close()


if __name__ == "__main__":
    main()
