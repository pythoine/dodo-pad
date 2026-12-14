from __future__ import annotations

import json
import os
import signal
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

from .runtime_paths import resolve_native_helper

_active_child: subprocess.Popen[str] | None = None
_cleanup_paths: set[Path] = set()


def emit(kind: str, message: str, percent: int | None = None, **extra: Any) -> None:
    payload: dict[str, Any] = {"type": kind, "message": message}
    if percent is not None:
        payload["percent"] = percent
    payload.update(extra)
    print(json.dumps(payload), flush=True)


def fail(message: str) -> None:
    emit("error", message)
    raise SystemExit(1)


def cleanup(*_args: Any) -> None:
    global _active_child
    if _active_child is not None and _active_child.poll() is None:
        _active_child.terminate()
        try:
            _active_child.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            _active_child.kill()
    for path in list(_cleanup_paths):
        try:
            if path.is_file():
                path.unlink()
        except OSError:
            pass
    raise SystemExit(130)


signal.signal(signal.SIGTERM, cleanup)
signal.signal(signal.SIGINT, cleanup)


def varlen(value: int) -> bytes:
    value = max(0, int(value)); buffer = value & 0x7F; out = bytearray()
    while (value := value >> 7):
        buffer <<= 8; buffer |= (value & 0x7F) | 0x80
    while True:
        out.append(buffer & 0xFF)
        if buffer & 0x80: buffer >>= 8
        else: break
    return bytes(out)


def meta_event(delta: int, kind: int, data: bytes) -> bytes:
    return varlen(delta) + bytes([0xFF, kind]) + varlen(len(data)) + data


def track_chunk(events: list[tuple[int, int, bytes]]) -> bytes:
    events.sort(key=lambda item: (item[0], item[1])); body = bytearray(); last = 0
    for tick, _priority, raw in events:
        body += varlen(tick - last) + raw; last = tick
    body += meta_event(0, 0x2F, b"")
    return b"MTrk" + struct.pack(">I", len(body)) + bytes(body)


def midi_tick(frame: int, sample_rate: int, bpm: float, ppq: int) -> int:
    return int(round(max(0, frame) / max(1, sample_rate) * (bpm / 60.0) * ppq))


def write_midi(snapshot: dict[str, Any], destination: Path) -> None:
    ppq = 480; bpm = float(snapshot.get("tempo_bpm") or 120.0); sample_rate = int(snapshot["sample_rate"])
    title = str(snapshot.get("title", "DoDo Pad Session")); tempo_us = int(round(60_000_000 / bpm))
    meta = [(0, 0, bytes([0xFF,0x03,len(title.encode())])+title.encode()), (0,0,bytes([0xFF,0x51,0x03])+tempo_us.to_bytes(3,"big"))]
    if snapshot.get("tempo_bpm") is None:
        note=b"DoDo Pad default tempo: 120 BPM (session tempo unavailable)"; meta.append((0,0,bytes([0xFF,0x01,len(note)])+note))
    track_events: list[tuple[int,int,bytes]] = [(0,0,bytes([0xFF,0x03,4])+b"Lead")]
    for note in snapshot.get("lead_events", []):
        pitch=int(note.get("midi_note",-1))
        if not 0 <= pitch <= 127: continue
        start=midi_tick(int(note.get("start_frame",0)),sample_rate,bpm,ppq); end=midi_tick(int(note.get("end_frame",note.get("start_frame",0))),sample_rate,bpm,ppq)
        if end <= start: end=start+1
        track_events.append((start,1,bytes([0x90,pitch,100]))); track_events.append((end,0,bytes([0x80,pitch,0])))
    tracks=[track_chunk(meta),track_chunk(track_events)]
    destination.write_bytes(b"MThd"+struct.pack(">IHHH",6,1,len(tracks),ppq)+b"".join(tracks))


def offline_tool() -> Path | None:
    return resolve_native_helper("dodo-pad-offline", "DODO_PAD_OFFLINE")


def run_audio(source: Path, output: Path, fmt: str) -> None:
    global _active_child
    tool=offline_tool()
    if tool is None: fail("Native offline processor not found in a supported runtime layout")
    proc=subprocess.Popen([str(tool),"export-audio","--input",str(source),"--output",str(output),"--format",fmt],text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    _active_child=proc
    try: stdout,stderr=proc.communicate()
    finally: _active_child=None
    if proc.returncode != 0: fail(stderr.strip() or stdout.strip() or "Audio export failed")


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2: fail("Usage: DoDo Pad --export-worker SNAPSHOT.json SPEC.json")
    snapshot=json.loads(Path(args[0]).read_text(encoding="utf-8")); spec=json.loads(Path(args[1]).read_text(encoding="utf-8"))
    destination=Path(str(spec.get("destination",""))).expanduser().resolve(); kind=str(spec.get("kind","")); fmt=str(spec.get("format","wav"))
    if not destination.name: fail("Choose an export destination")
    if destination.exists() and not bool(spec.get("overwrite",False)): fail(f"Destination already exists: {destination}")
    destination.parent.mkdir(parents=True,exist_ok=True)
    if kind == "midi":
        if destination.suffix.lower() != ".mid": destination=destination.with_suffix(".mid")
        stage=destination.with_name(f".{destination.name}.part-{os.getpid()}"); _cleanup_paths.add(stage)
        emit("progress","Writing MIDI",25); write_midi(snapshot,stage); os.replace(stage,destination); _cleanup_paths.discard(stage)
        emit("complete","MIDI export complete",100,destination=str(destination)); return 0
    if kind == "audio":
        suffix=".flac" if fmt=="flac" else ".wav"
        if destination.suffix.lower()!=suffix: destination=destination.with_suffix(suffix)
        stage=destination.with_name(f".{destination.name}.part-{os.getpid()}"); _cleanup_paths.add(stage)
        emit("progress","Writing audio",20); run_audio(Path(snapshot["source_audio"]),stage,fmt); os.replace(stage,destination); _cleanup_paths.discard(stage)
        emit("complete","Audio export complete",100,destination=str(destination)); return 0
    fail("Unknown export type")


if __name__ == "__main__":
    raise SystemExit(main())
