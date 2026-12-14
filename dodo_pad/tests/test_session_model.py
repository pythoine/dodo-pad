import json
import tempfile
from pathlib import Path
from dodo_pad.session import SessionWorkspace


def main() -> None:
    s = SessionWorkspace("0.1.4")
    try:
        s.begin_recording(sample_rate=48000, settings={"audio_settings": {"monitor_gain": 1.0}})
        s.ingest_pitch({"session_frame": 0, "voiced": True, "note": "D4", "hz": 293.66, "cents": 0.0, "confidence": 0.9, "recording_frames": 512})
        s.ingest_pitch({"session_frame": 1024, "voiced": False, "recording_frames": 1024})
        s.finish_recording(1024)
        assert len(s.lead_events) == 1
        (s.root / "audio" / "original.wav").write_bytes(b"test")
        with tempfile.TemporaryDirectory() as td:
            saved = s.save(Path(td) / "test.dodo-session")
            loaded = SessionWorkspace.load(saved, "0.1.4")
            try:
                assert loaded.lead_events[0]["note"] == "D4"
                manifest = json.loads((loaded.root / "session.json").read_text())
                assert manifest["schema_version"] == 3
                assert manifest["application_version"] == "0.1.4"
                assert "harmony" not in manifest
                assert "arrangement" not in manifest
            finally:
                loaded.close()
    finally:
        s.close()


if __name__ == "__main__":
    main()
