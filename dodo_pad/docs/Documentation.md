# DoDo Pad Documentation — 0.3.2

**DoDo Pad** is a playful Linux voice-to-pitch, recording and transcription application. *DoDo* refers both to the musical span from Do to Do and to the approved singing-dodo mascot contained inside the family's dark notebook icon.

## 0.1.0 direction

0.1.0 deliberately removes the experimental vocal-harmoniser feature set. The live harmoniser proved too fragile and distracting from the parts of DoDo Pad that already work well. This is a real source purge, not a hidden/disabled feature.

DoDo Pad now focuses on:

- live microphone pitch detection with note, Hz, cents, confidence and input level
- classic media-player-style live visualisation with Alchemy, Bars & Waves, Battery, Ambience, Spikes, Waveform, Mirror, Pitch Trail and Auto modes
- optional dry-input monitoring through a selected JACK/PipeWire-JACK output
- non-destructive session recording of the authoritative dry vocal
- saved detected-note events with sample-frame timing
- WAV/FLAC import for offline pitch analysis and transcription
- lead audio export to WAV or FLAC
- lead-note MIDI export
- schema-versioned DoDo Pad sessions

## Removed in 0.1.0

The following are removed from the source and UI:

- harmony engine and harmony styles
- generated harmony voices
- Rubber Band / `rubberband-devel` dependency
- formant controls, harmony gain and harmony mute controls
- reharmonising and harmony preview rendering
- harmony events and arrangements in newly saved sessions
- harmony stems/full-mix export
- harmony-related native tests

Older schema-1 and schema-2 sessions can still be opened. DoDo Pad reads their source audio and lead-note analysis, ignores legacy harmony data, and saves them as clean schema-3 sessions.

## Build dependencies on Fedora

```bash
sudo dnf install \
  pipewire-jack-audio-connection-kit-devel \
  aubio-devel \
  libsndfile-devel \
  libsamplerate-devel \
  gcc-c++ pkgconf-pkg-config python3-pip
```

Rubber Band is no longer required.

Python dependency:

```bash
python3 -m pip install PySide6
```

Launch the canonical source entry normally:

```bash
python3 main.py
```

If the native helpers are absent, DoDo Pad offers a simple one-time graphical build. **File → Native Components…** provides XDG-aware dependency/helper status, Build/Rebuild controls and build output. Successful source builds are stored in a content-keyed XDG cache and automatically reused across fresh source extractions and UI-only releases.

## Help

The Help menu follows the Nuxpad convention: **Documentation (F1)**, **Keyboard Shortcuts**, **GitHub Repository**, **Raise an Issue**, and **About DoDo Pad**, separated into the same help / project links / About groups. The DoDo-specific **Native Components…** utility lives under **File**. Documentation (F1) opens the public root `README.md` through the operating system's default application. This long-form document remains bundled at `dodo_pad/docs/Documentation.md`.

## Native components

0.2.4 stores development helpers under `$XDG_CACHE_HOME/dodo-pad/native/<build-key>/` (normally `~/.cache/dodo-pad/native/<build-key>/`). The build key is derived from the native source/build inputs and platform rather than the application version, so UI-only releases reuse the same helpers while native-code changes automatically receive a new cache directory.

`dodo_pad/native/build-native.sh` remains the non-interactive build/staging interface for packaging and automation, but its default development output is now the same XDG cache. A generic packager can still stage the binaries:

```bash
DESTDIR="$APPDIR" PREFIX=/usr ./dodo_pad/native/build-native.sh --install
```

The install destination is `$DESTDIR$PREFIX/libexec/dodo-pad/`. Runtime lookup prefers packaged helpers, then the matching XDG-cached helpers, with the old source-tree build location retained only as a compatibility fallback. No precompiled native binaries are carried in the canonical source tree.

## Live workflow

1. Choose the microphone under **Input**.
2. Optionally choose an **Output** and set Monitor level if you want to hear the dry input.
3. Press **Start** (or `F5`).
4. Sing or hum; DoDo Pad shows the stable note, frequency, cents and confidence alongside a live real-sample visualisation. Choose **Alchemy**, **Bars & Waves**, **Battery**, **Ambience**, **Spikes**, **Waveform**, **Mirror**, **Pitch Trail**, or **Auto** from the visualisation card.
5. Press **Record** (or `Shift+F5`) to create a session recording and lead-note event list. The same shortcut stops recording.
6. Stop recording; DoDo Pad switches to **Session**, where **Play / Pause / Stop** and a seek control let you hear the authoritative recording immediately.

## Offline workflow

Use **File → Open Recording…** for WAV or FLAC. DoDo Pad converts the file to its mono working format, performs slower offline pitch analysis, stores the detected note sequence in the session, and makes the authoritative recording available to the same in-app Session playback controls.

## Export

**Export → Audio** writes the authoritative vocal as WAV 32-bit float or FLAC 24-bit. **Export → MIDI** writes the stored lead-note events as a Standard MIDI File. MIDI timing is derived from sample-frame positions; 120 BPM is explicitly used as a default mapping when the session has no tempo metadata.

## Universal runtime layouts

0.1.2 resolves the application-owned `dodo-pad-engine` and `dodo-pad-offline` helpers without depending on the current working directory. Supported lookup layouts include the source/development tree, installed `bin`/`libexec/dodo-pad`, PyInstaller extraction/OneDir, AppImage `AppDir/usr`, and Flatpak-style `/app` prefixes. `DODO_PAD_ENGINE` and `DODO_PAD_OFFLINE` remain explicit overrides.

Export remains isolated in a child process. Source/Portable Python runs re-enter canonical `main.py --export-worker`; frozen runs re-enter the DoDo Pad executable itself, rather than assuming the frozen `sys.executable` is a Python interpreter.

## Session format

0.1.2 writes schema **3**. Sessions remain ordinary directories with `session.json`, authoritative audio under `audio/`, and analysis data under `analysis/`.

## Identity

- Application: DoDo Pad
- Version: `0.3.2`
- Technical ID: `dodo-pad`
- Python package: `dodo_pad`
- Publisher: `brunonlinespace`


## License

DoDo Pad is licensed under the **GNU General Public License v3.0 or later**. See `LICENSE` for the complete licence text.
