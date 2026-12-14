import json
import tempfile
from pathlib import Path
from dodo_pad.session import SessionWorkspace


def main() -> None:
    with tempfile.TemporaryDirectory() as td:
        legacy = Path(td) / "legacy.dodo-session"
        (legacy / "audio").mkdir(parents=True)
        (legacy / "analysis").mkdir()
        (legacy / "arrangement").mkdir()
        (legacy / "renders").mkdir()
        (legacy / "audio" / "original.wav").write_bytes(b"legacy")
        notes = [{"start_frame": 0, "end_frame": 1000, "note": "D4", "midi_note": 62, "confidence": .9}]
        (legacy / "analysis" / "notes.json").write_text(json.dumps(notes))
        (legacy / "arrangement" / "legacy-generated.json").write_text("[]")
        (legacy / "renders" / "legacy-preview.wav").write_bytes(b"old")
        (legacy / "session.json").write_text(json.dumps({
            "schema_version": 2,
            "application_version": "0.0.9",
            "audio": {"sample_rate": 48000, "source": "audio/original.wav", "recorded_frames": 1000},
            "source": {"kind": "live"},
            "analysis": {"version": 1},
            "arrangement": {"active": "arrangement/legacy-generated.json"},
        }))
        session = SessionWorkspace.load(legacy, "0.1.4")
        try:
            assert session.lead_events[0]["note"] == "D4"
            assert not (session.root / "arrangement").exists()
            assert not (session.root / "renders").exists()
            saved = session.save(Path(td) / "migrated.dodo-session")
            manifest = json.loads((saved / "session.json").read_text())
            assert manifest["schema_version"] == 3
            assert "arrangement" not in manifest
        finally:
            session.close()


if __name__ == "__main__":
    main()
