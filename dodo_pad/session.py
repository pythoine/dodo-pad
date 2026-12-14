from __future__ import annotations

import json
import math
import shutil
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 3
SUPPORTED_SCHEMA_VERSIONS = {1, 2, 3}
SESSION_SUFFIX = ".dodo-session"


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


@dataclass
class SessionWorkspace:
    app_version: str
    root: Path = field(init=False)
    saved_path: Path | None = None
    dirty: bool = False
    recording: bool = False
    sample_rate: int = 48000
    recorded_frames: int = 0
    created_at: str = field(default_factory=_utc_now)
    settings: dict[str, Any] = field(default_factory=dict)
    lead_events: list[dict[str, Any]] = field(default_factory=list)
    source_kind: str = "new"
    imported_from: str | None = None
    analysis_version: int = 0
    _lead_open: dict[str, Any] | None = None
    _last_frame: int = 0

    def __post_init__(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="dodo-pad-session-"))
        self._ensure_layout()

    def _ensure_layout(self) -> None:
        for name in ("audio", "analysis"):
            (self.root / name).mkdir(parents=True, exist_ok=True)

    def _purge_legacy_generated_audio(self) -> None:
        # Pre-0.1.0 sessions may contain generated-arrangement/render folders.
        # They are deliberately outside the 0.1.0 product model and are removed
        # from the temporary workspace before the session is saved again.
        shutil.rmtree(self.root / "arrangement", ignore_errors=True)
        shutil.rmtree(self.root / "renders", ignore_errors=True)

    @classmethod
    def load(cls, path: Path, app_version: str) -> "SessionWorkspace":
        path = path.resolve()
        manifest_path = path / "session.json"
        if not manifest_path.is_file():
            raise ValueError("Selected folder does not contain session.json")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        schema = int(manifest.get("schema_version", 0))
        if schema not in SUPPORTED_SCHEMA_VERSIONS:
            raise ValueError(f"Unsupported DoDo Pad session schema: {schema}")

        obj = cls(app_version)
        shutil.rmtree(obj.root)
        shutil.copytree(path, obj.root)
        obj._ensure_layout()
        obj._purge_legacy_generated_audio()
        obj.saved_path = path
        obj.created_at = str(manifest.get("created_at", _utc_now()))
        audio = dict(manifest.get("audio", {}))
        obj.sample_rate = int(audio.get("sample_rate", 48000))
        obj.recorded_frames = int(audio.get("recorded_frames", 0))
        obj.settings = {"audio_settings": dict(manifest.get("audio_settings", {}))}
        source = dict(manifest.get("source", {})) if schema >= 2 else {}
        obj.source_kind = str(source.get("kind", "live" if audio.get("source") else "new"))
        imported = source.get("imported_from")
        obj.imported_from = str(imported) if imported else None
        analysis = dict(manifest.get("analysis", {})) if schema >= 2 else {}
        obj.analysis_version = int(analysis.get("version", 0))
        notes = obj.root / "analysis" / "notes.json"
        obj.lead_events = json.loads(notes.read_text(encoding="utf-8")) if notes.is_file() else []
        obj.dirty = schema != SCHEMA_VERSION
        return obj

    def close(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)

    def reset(self) -> None:
        old = self.root
        self.root = Path(tempfile.mkdtemp(prefix="dodo-pad-session-"))
        shutil.rmtree(old, ignore_errors=True)
        self.saved_path = None
        self.dirty = False
        self.recording = False
        self.sample_rate = 48000
        self.recorded_frames = 0
        self.created_at = _utc_now()
        self.settings = {}
        self.lead_events.clear()
        self.source_kind = "new"
        self.imported_from = None
        self.analysis_version = 0
        self._lead_open = None
        self._last_frame = 0
        self._ensure_layout()

    def begin_recording(self, *, sample_rate: int, settings: dict[str, Any]) -> None:
        self.sample_rate = int(sample_rate)
        self.settings = settings
        self.recorded_frames = 0
        self.source_kind = "live"
        self.imported_from = None
        self.analysis_version = 0
        for stale in (
            self.root / "audio" / "original.wav",
            self.root / "audio" / "live-mix.wav",
            self.root / "analysis" / "pitch.jsonl",
            self.root / "analysis" / "notes.tsv",
            self.root / "analysis" / "notes.json",
        ):
            stale.unlink(missing_ok=True)
        self._purge_legacy_generated_audio()
        self.lead_events.clear()
        self._lead_open = None
        self._last_frame = 0
        self.recording = True
        self.dirty = True
        self._ensure_layout()

    def prepare_import(self, source: Path, *, sample_rate: int, settings: dict[str, Any]) -> None:
        self.reset()
        self.sample_rate = int(sample_rate)
        self.settings = settings
        self.source_kind = "imported"
        self.imported_from = str(source.resolve())
        self.dirty = True

    def _close_lead(self, frame: int) -> None:
        if self._lead_open is not None:
            self._lead_open["end_frame"] = max(int(frame), int(self._lead_open["start_frame"]))
            self.lead_events.append(self._lead_open)
            self._lead_open = None

    def ingest_pitch(self, message: dict[str, Any]) -> None:
        if not self.recording:
            return
        frame = max(0, int(message.get("session_frame", 0)))
        self._last_frame = max(self._last_frame, frame)
        voiced = bool(message.get("voiced", False))
        if voiced:
            note = str(message.get("note", "—"))
            hz = max(float(message.get("hz", 440.0)), 1e-6)
            midi = int(round(69 + 12 * math.log2(hz / 440.0)))
            if self._lead_open is None or self._lead_open.get("note") != note:
                self._close_lead(frame)
                self._lead_open = {
                    "start_frame": frame,
                    "end_frame": frame,
                    "note": note,
                    "midi_note": midi,
                    "mean_cents": float(message.get("cents", 0.0)),
                    "confidence": float(message.get("confidence", 0.0)),
                    "origin": "live-detected",
                }
            else:
                self._lead_open["end_frame"] = frame
        else:
            self._close_lead(frame)
        self.recorded_frames = max(self.recorded_frames, int(message.get("recording_frames", frame)))

    def finish_recording(self, frames: int | None = None) -> None:
        final = max(self._last_frame, int(frames or 0))
        self._close_lead(final)
        self.recorded_frames = max(self.recorded_frames, final)
        self.recording = False
        self.dirty = True
        self.write_metadata()

    def apply_offline_result(self, result: dict[str, Any], settings: dict[str, Any]) -> None:
        notes = self.root / "analysis" / "notes.json"
        self.lead_events = json.loads(notes.read_text(encoding="utf-8")) if notes.is_file() else []
        self.sample_rate = int(result.get("sample_rate", self.sample_rate))
        self.recorded_frames = int(result.get("frames", self.recorded_frames))
        self.analysis_version = int(result.get("analysis_version", self.analysis_version or 1))
        self.settings = settings
        self._purge_legacy_generated_audio()
        self.dirty = True
        self.write_metadata()

    def write_metadata(self) -> None:
        self._purge_legacy_generated_audio()
        original = self.root / "audio" / "original.wav"
        pitch_track = self.root / "analysis" / "pitch.jsonl"
        notes_cache = self.root / "analysis" / "notes.tsv"
        manifest = {
            "schema_version": SCHEMA_VERSION,
            "application_version": self.app_version,
            "created_at": self.created_at,
            "modified_at": _utc_now(),
            "source": {"kind": self.source_kind, "imported_from": self.imported_from},
            "audio": {
                "sample_rate": self.sample_rate,
                "channels": 1,
                "source": "audio/original.wav" if original.is_file() else None,
                "format": "WAV 32-bit float" if original.is_file() else None,
                "recorded_frames": self.recorded_frames,
                "duration_seconds": (self.recorded_frames / self.sample_rate) if self.sample_rate else 0.0,
            },
            "audio_settings": dict(self.settings.get("audio_settings", {})),
            "analysis": {
                "version": self.analysis_version,
                "origin": "offline" if self.analysis_version > 0 else ("live" if self.lead_events else "none"),
                "pitch_track": "analysis/pitch.jsonl" if pitch_track.is_file() else None,
                "notes": "analysis/notes.json",
                "notes_cache": "analysis/notes.tsv" if notes_cache.is_file() else None,
            },
            "data": {"lead_events": "analysis/notes.json"},
        }
        _write_json(self.root / "session.json", manifest)
        _write_json(self.root / "analysis" / "notes.json", self.lead_events)

    def save(self, destination: Path | None = None) -> Path:
        if self.recording:
            raise ValueError("Stop recording before saving the session")
        if destination is None:
            if self.saved_path is None:
                raise ValueError("A destination is required for an unsaved session")
            destination = self.saved_path
        destination = destination.expanduser().resolve()
        if destination.suffix != SESSION_SUFFIX:
            destination = destination.with_name(destination.name + SESSION_SUFFIX)
        self.write_metadata()
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() and not destination.is_dir():
            raise ValueError("Session destination exists and is not a directory")
        stage = Path(tempfile.mkdtemp(prefix=f".{destination.name}.stage-", dir=destination.parent))
        shutil.rmtree(stage)
        backup = destination.with_name(f".{destination.name}.backup")
        try:
            shutil.copytree(self.root, stage)
            if backup.exists():
                shutil.rmtree(backup)
            if destination.exists():
                destination.rename(backup)
            stage.rename(destination)
            if backup.exists():
                shutil.rmtree(backup)
        except Exception:
            shutil.rmtree(stage, ignore_errors=True)
            if not destination.exists() and backup.exists():
                backup.rename(destination)
            raise
        self.saved_path = destination
        self.dirty = False
        return destination

    def export_snapshot(self, settings: dict[str, Any] | None = None) -> dict[str, Any]:
        source = self.root / "audio" / "original.wav"
        if not source.is_file():
            raise ValueError("This session has no authoritative audio to export")
        if self.saved_path is not None:
            title = self.saved_path.name
            if title.endswith(SESSION_SUFFIX):
                title = title[:-len(SESSION_SUFFIX)]
        elif self.imported_from:
            title = Path(self.imported_from).stem
        else:
            title = "DoDo Pad Session"
        selected_settings = settings if settings is not None else self.settings
        frozen_settings = json.loads(json.dumps(selected_settings))
        return {
            "snapshot_version": 2,
            "application_version": self.app_version,
            "session_schema": SCHEMA_VERSION,
            "title": title,
            "sample_rate": int(self.sample_rate),
            "recorded_frames": int(self.recorded_frames),
            "source_audio": str(source.resolve()),
            "audio_settings": frozen_settings.get("audio_settings", {}),
            "lead_events": json.loads(json.dumps(self.lead_events)),
            "analysis_version": int(self.analysis_version),
            "tempo_bpm": None,
        }

    def summary(self) -> dict[str, Any]:
        return {
            "lead_count": len(self.lead_events),
            "last_lead": self.lead_events[-1]["note"] if self.lead_events else "—",
            "source_kind": self.source_kind,
        }
