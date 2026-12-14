<p align="center">
  <a href="https://github.com/pythoine/dodo-pad">
    <img
      src="dodo_pad/assets/dodo-pad.png"
      alt="DoDo Pad"
      width="256"
    >
  </a>
</p>

# DoDo Pad

**Friendly. Fast. Focused.**

DoDo Pad is a playful voice-to-pitch, recording, transcription and live-visualisation application for Linux. It combines real-time pitch detection with session recording, offline analysis, immediate playback, audio/MIDI export, and classic media-player-inspired visualisations without reintroducing the abandoned vocal-harmoniser feature set.

Current release: **0.3.2**

Repository: <https://github.com/pythoine/dodo-pad>

## What DoDo Pad is

DoDo Pad is designed as a focused musical utility for singing, humming and other monophonic input. It listens through JACK/PipeWire-JACK, reports the detected note and pitch, can record the authoritative dry signal into a session, and can analyse imported WAV/FLAC recordings offline. WAV and FLAC files can also be routed directly to DoDo Pad by Suite Pythoine or passed on the command line.

The name *DoDo* refers both to the musical span from Do to Do and to the singing-dodo mascot used by the application.

## Highlights

- Live note, frequency, cents, confidence and input-level display.
- Selectable JACK/PipeWire-JACK input and output routing.
- Classic media-player-inspired live visualisations: **Alchemy, Bars & Waves, Battery, Ambience, Spikes, Waveform, Mirror, Pitch Trail, and Auto**.
- Session recording of the authoritative dry input.
- Immediate **Play / Pause / Stop** playback after recording.
- WAV/FLAC import with offline pitch analysis and detected-note transcription.
- Lead audio export to WAV or FLAC.
- Lead-note MIDI export.
- Content-keyed XDG native-helper cache so unchanged native code is built once and reused across source updates.
- Graphical **File → Native Components…** build/status workflow for source development.
- Bundled application documentation and searchable Keyboard Shortcuts dialog.

## Interface

DoDo Pad keeps its command structure compact:

**File · Help**

### File

- New Session
- Open Session…
- Open Recording… — `Ctrl+Shift+O`
- Save Session
- Save Session As…
- Export… — `Ctrl+E`
- Native Components…
- Quit

### Live shortcuts

- Start / Stop — `F5`
- Record / Stop — `Shift+F5`

### Help

- Documentation
- Keyboard Shortcuts
- GitHub Repository
- Raise an Issue
- About DoDo Pad

## Running from source

DoDo Pad requires Python 3.11+, PySide6 6.x, a C++17 compiler, `pkg-config`, JACK/PipeWire-JACK development files, aubio, libsndfile, and libsamplerate.

Install the Python dependency and start the canonical entry point:

```bash
python3 -m pip install .
python3 main.py
```

If the native helpers are not already present in the matching XDG cache, DoDo Pad offers to build them graphically. **File → Native Components…** also provides manual Build/Rebuild controls and build output.

Use **Help → Documentation (F1)** to open this public README. The preserved long-form application and technical documentation is bundled at `dodo_pad/docs/Documentation.md`.

## License

DoDo Pad is licensed under the **GNU General Public License v3.0 or later**.

See `LICENSE` for the complete licence text.

## Links

- DoDo Pad: <https://github.com/pythoine/dodo-pad>
- Issues: <https://github.com/pythoine/dodo-pad/issues>
- Suite Pythoine: <https://github.com/pythoine/suite>
- Publisher: <https://github.com/brunonlinespace>

Copyright © 2026 Bruno Machado.
