# Changelog

## 0.3.2

- Map `F5` to Live Start / Stop.
- Map `Shift+F5` to Record / Stop.
- Expose both commands through the searchable Keyboard Shortcuts dialog under the Live category.
- No audio-engine, recording, session, routing, visualisation, XDG-cache, export, metadata, title-bar, menu-order or artwork changes.

## 0.3.1

- Corrects Pythoine capability metadata to declare `create: true`, matching DoDo Pad's existing New Session workflow.
- No application behavior, routing, audio, visualisation, session, playback, export, XDG-cache, native-build or artwork changes.

## 0.3.0

- Reclassify DoDo Pad as a Pythoine `editor` with routed opening for `.wav` and `.flac` recordings.
- Add command-line routed opening through the canonical entry point using the existing offline-analysis workflow.
- Add Open Recording `Ctrl+Shift+O` and Export `Ctrl+E`.
- Complete Keyboard Shortcuts dialog styling to the Nuxpad-family dark dialog convention.
- Simplify the main title bar to `session — DoDo Pad`, with no version number.

## 0.2.9

- Reconciles Python dependency declaration into root `pyproject.toml` as the sole dependency declaration and removes the duplicate `dodo_pad/requirements.txt`.
- Moves the existing byte-identical GNU GPLv3 licence text from `dodo_pad/LICENSE` to root `LICENSE`, with no duplicate.
- Updates current README/documentation/install-path references and package-contract regression assertions only; application capabilities remain unchanged (`routing`, `open`, and `create` all remain false).
- Makes no UI, pitch-analysis, native-audio, XDG-cache, visualisation, recording, session, playback, offline-analysis, export-format, or artwork changes.

## 0.2.8

- Switches both live and offline aubio pitch detection from `yinfft` to `yinfast` so the confidence telemetry is no longer pinned to zero by the `yinfft` confidence path for DoDo Pad's vocal/instrument frequency range.
- Preserves the existing 4096/512 live analysis geometry, 8192/512 offline analysis geometry, tolerance 0.30, silence threshold, stabilizer, JACK callback, recording, visualisation, session, playback, export, XDG native cache and artwork.
- Adds a permanent pitch-detector contract test requiring `yinfast` in both native analyzers and rejecting `yinfft` outside historical changelog text.

## 0.2.7

- Corrects **Help → Documentation / F1** to open the public root `README.md`; the preserved long-form documentation remains bundled at `dodo_pad/docs/Documentation.md`.
- Corrects the Pythoine component classification from the invalid `tool` value to `extension`.
- No audio, visualisation, XDG cache, session, playback, export, native-build or artwork changes.

## 0.2.6

- Moves the previous long-form root README into `dodo_pad/docs/Documentation.md` as the bundled application documentation.
- Rewrites root `README.md` as the concise public-facing Pythoine-family README.
- Help → Documentation now opens the bundled internal Documentation file rather than the public repository README.
- Declares DoDo Pad under **GPL-3.0-or-later**, includes the complete GPLv3 text at `dodo_pad/LICENSE`, and adds the Nuxpad-style GPL reference to About.
- Public Links are exactly: DoDo Pad, Issues, Suite Pythoine, Publisher.
- No XDG cache, visualiser, native audio, recording, playback, session, offline-analysis, export, artwork, or native-build behaviour changes.

## 0.2.5

- Removes the unrequested icons from Help-menu actions.
- Moves **Native Components…** from Help to File while preserving the 0.2.2 XDG cache/build behaviour unchanged.
- Leaves the existing Help separators/order otherwise unchanged: Documentation, Keyboard Shortcuts, project links, About.
- No visualiser, native audio, XDG cache, recording, playback, session, offline-analysis, export, artwork, or build-contract changes.

## 0.2.4

- Aligns the Help menu with the Nuxpad 2.4.0 convention: Documentation (F1), Keyboard Shortcuts, project repository/issue links, and About grouping, while retaining DoDo Pad's Native Components utility in the help group.
- Adds local public README documentation opening and a searchable, alternating-row Keyboard Shortcuts dialog.
- Replaces the one-line message-box About with the Nuxpad-style 640×480 non-modal About dialog: centered 112 px logo, application name, version, `Friendly. Fast. Focused.` tagline, concise product description, repository link, technology line, and Bruno Machado `(brunonlinespace)` attribution with only `brunonlinespace` linked.
- Does not invent a licence line because DoDo Pad does not currently declare project licence metadata.
- Corrects the public README's stale 0.2.2 statement that the Native Components dialog had been removed.
- No XDG native cache, visualiser, audio engine, recording, playback, session, offline-analysis, export, artwork, or native-build behaviour changes.

## 0.2.3

- Restored **Help → Native Components…** with XDG-cache-aware dependency/helper status, manual Build/Rebuild, and build output.
- Replaced native combo-box dropdown glyphs with a clean app-painted chevron and removed the platform-specific arrow button treatment.
- Retained the 0.2.2 content-keyed XDG native-helper cache and automatic one-time build prompt unchanged.

## 0.2.2

- Moves source/development native helper output to a content-keyed XDG cache under `$XDG_CACHE_HOME/dodo-pad/native/<build-key>/` (normally `~/.cache/dodo-pad/native/<build-key>/`).
- Derives the build key from native source/build inputs plus the platform, so fresh source extractions and UI-only releases reuse existing helpers while native changes automatically trigger one new build.
- Runtime helper lookup now checks packaged helpers first, then the matching XDG cache; the old `dodo_pad/native/build/` location remains only as a compatibility fallback.
- Removes the large Native Components status-table dialog and its Help-menu entry. When helpers are missing, DoDo Pad uses a compact one-time graphical build prompt, builds asynchronously into XDG cache, and retries the engine automatically.
- Leaves pitch detection, JACK realtime callback, visualisation, recording, session, playback, offline analysis, export and approved artwork unchanged.

## 0.2.1

- Removes the unintended stacked dark rectangles inside Live cards by keeping content labels transparent over the application-owned card surface.
- Restores the earlier real-data **Waveform**, **Mirror**, and **Pitch Trail** visual modes alongside the 0.2.0 XP-era preset family.
- **Auto** now rotates through all eight rendered modes: Alchemy, Bars & Waves, Battery, Ambience, Spikes, Waveform, Mirror, and Pitch Trail.
- Reuses the existing 64-point waveform, detected-pitch history and 32-band spectrum telemetry; no native audio, JACK callback, recording, session, playback, offline-analysis or export behavior changes.

## 0.2.0

- Replaces the diagnostic-style Waveform / Mirror / Pitch Trail visualiser with a larger XP-era media-player-inspired visualisation surface.
- Adds six selectable modes: **Alchemy**, **Bars & Waves**, **Battery**, **Ambience**, **Spikes**, and **Auto**. Auto rotates through the five rendered modes periodically.
- Adds 32 logarithmically spaced frequency-band magnitudes to the existing pitch telemetry. Spectrum work runs only on the non-realtime analysis worker; the JACK callback remains unchanged.
- Uses animated trails, spectrum history, peak falloff, radial symmetry, particles and audio-reactive geometry rather than plain waveform plotting.
- Enlarges the Live visualisation card and gives it twice the horizontal stretch of the detected-pitch card.
- Keeps recording, session, playback, offline analysis, export, native-helper discovery/build, identity and artwork unchanged.

## 0.1.9

- Adds the missing live visualisation feature to the Live workspace without changing pitch-detection or recording semantics.
- Sends a 64-sample downsampled waveform snapshot from the existing non-realtime analysis worker every pitch telemetry cycle; the JACK realtime callback remains unchanged.
- Adds three selectable visual modes: **Waveform**, **Mirror**, and **Pitch Trail**. Waveform/Mirror use real microphone samples; Pitch Trail uses the real detected pitch history.
- Places the visualisation beside the existing detected-pitch card so the central Live workspace remains vertically spacious.
- Adds permanent regression coverage that keeps visualisation sampling out of the JACK callback and verifies the real-data UI wiring.
- No session schema, recording format, playback, offline analysis, export, native-helper discovery/build, identity, artwork, or packaging changes.

## 0.1.8

- Hides the Session offline-analysis and export progress bars completely while their operations are idle.
- Shows each progress bar only for the lifetime of its corresponding active analysis/export process, including start-up progress, and hides it again on completion, failure or cancellation.
- Resets the relevant progress indicator at the start of each new operation so stale completion text/values are never exposed.
- No recording, playback, pitch-analysis, native-engine, session, export-format, artwork, identity, or other UI-layout changes.

## 0.1.7

- Corrects a PySide6/QtMultimedia startup crash in Session playback caused by directly connecting Qt `positionChanged(qlonglong)` / `durationChanged(qlonglong)` signals to application `Signal(int)` signals.
- Routes both QtMultimedia signals through Python forwarding callables and emits normal Python `int` values to the existing application-facing signals.
- Adds a permanent regression assertion preventing the incompatible direct signal-to-signal connections from returning.
- No playback controls, audio format, native engine, recording, session schema, offline analysis, export, native build, identity, artwork, or UI-layout changes.

## 0.1.6

- Adds immediate in-app playback of the authoritative session recording with Play, Pause, Stop, seek and elapsed/total time controls.
- Makes newly finished live recordings immediately playable from the Session workspace; imported recordings become playable as soon as offline analysis completes.
- Stops live microphone monitoring when session playback begins so playback is not mixed with the active microphone path.
- Adds **Help → Native Components…** with graphical dependency status and Build/Rebuild Components controls for canonical source/development builds.
- Runs the existing `dodo_pad/native/build-native.sh` contract through Qt `QProcess`, shows build output in-app, and retries the native audio engine after a successful first build without requiring an application restart.
- Keeps installed/frozen artifacts strict: AppImage/Flatpak/frozen builds must ship native helpers and do not offer in-artifact compilation as a workaround.
- No pitch-analysis, recording-format, session-schema, offline-analysis, export-format, native C++ algorithm, identity, or artwork changes.

## 0.1.5

- Removes CMake from the DoDo Pad native build path.
- Moves the existing C++ sources into `dodo_pad/native/engine/` and `dodo_pad/native/offline/` without changing their runtime algorithms.
- Adds `dodo_pad/native/build-native.sh`, which compiles the two application-owned helpers directly with C++17 and `pkg-config` (`jack`, `aubio`, `sndfile`, `samplerate`).
- Supports development builds in `dodo_pad/native/build/` and generic packaging staging through `DESTDIR`/`PREFIX` into `libexec/dodo-pad/`.
- Removes `dodo_pad/engine/CMakeLists.txt` and the old CMake-driven `scripts/build-engine.sh`.
- Updates only source-path/build QA required by the native build simplification; no UI, pitch, audio, recording, session, offline-analysis, export-format, identity, artwork or appearance behavior changes are intended.

## 0.1.4

- Normalises the Pythoine source tree so the source root contains only `main.py`, `suite-pythoine-component.json`, public `README.md`, and `pyproject.toml`.
- Moves engine sources, scripts, tests, internal changelog, requirements, `.gitignore`, and the sole authoritative checksum manifest under `dodo_pad/`.
- Updates only path/version wiring required by the new canonical layout; application features, UI, audio, sessions, offline analysis, export behaviour, identity, dependencies, and approved artwork are unchanged.
- Keeps `dodo_pad/SOURCE_MANIFEST.sha256` as the single complete-tree source-integrity manifest.

## 0.1.3

AppStream identity corrective built directly from issued 0.1.2.

- Corrects the canonical AppStream ID from the invalid non-rDNS `dodo-pad` value to the authoritative reverse-DNS ID `io.github.brunonlinespace.dodopad`.
- Preserves repository `https://github.com/pythoine/dodo-pad`, technical ID `dodo-pad`, desktop ID `dodo-pad`, publisher `brunonlinespace`, component kind and capability declarations.
- Makes no feature, UI, pitch-analysis, audio, recording, session, offline-analysis, export-format, runtime-helper, artwork or appearance change.
- Refreshes version authorities, Universal-contract expectations and the authoritative source manifest only as required by this corrective.

## 0.1.2

Pythoine Universal Runtime / Freeze Corrective built directly from issued 0.1.1.

- Adds one application-owned native-helper resolver shared by the live engine, offline processor and export worker.
- Resolves helpers independently of the current working directory across source/development, installed prefix/libexec, PyInstaller extraction/OneDir, AppImage AppDir and Flatpak-style `/app` layouts.
- Preserves the explicit `DODO_PAD_ENGINE` and `DODO_PAD_OFFLINE` developer/runtime overrides.
- Removes `sys.executable -m dodo_pad.export_worker` from export startup.
- Source/Portable Python export re-enters canonical root `main.py --export-worker`; frozen builds re-enter the frozen DoDo Pad executable with the same internal mode, so frozen execution no longer assumes `sys.executable` is an external Python interpreter.
- Adds permanent runtime-layout QA, including source paths containing spaces and frozen/source export command assertions.
- Makes no UI, pitch-analysis, audio, recording, session, offline-analysis, export-format, artwork or appearance change.

## 0.1.1

Pythoine Universal Architecture Foundation built directly from issued 0.1.0.

- Adds the canonical root `suite-pythoine-component.json` identity contract.
- Adds dependency-free `python3 -S main.py --version`, reporting `DoDo Pad 0.1.1` without importing GUI/runtime dependencies.
- Reconciles the PySide6 runtime declaration to `PySide6>=6.8,<7` in both `pyproject.toml` and `requirements.txt`.
- Adds authoritative complete-tree `SOURCE_MANIFEST.sha256` integrity coverage and a standalone verifier.
- Adds permanent Universal-contract QA for identity, version consistency, import safety and source-manifest tamper rejection.
- Makes no DoDo Pad feature, UI, pitch-analysis, recording, session, offline-analysis or export behaviour change.
- Leaves frozen/installed native-helper discovery and frozen-safe export-worker execution explicitly pending for 0.1.2.

## 0.1.0

Harmoniser purge and product-focus release built directly from issued 0.0.9.

- Removes the native harmony engine, generated harmony events and all harmony-style controls.
- Removes Rubber Band live pitch shifting and the `rubberband-devel` build dependency.
- Removes formant, harmony level/mute, aligned-harmony monitoring, reharmonising and harmony preview rendering.
- Removes harmony/full-mix/stem export; export is now authoritative lead audio (WAV/FLAC) or lead-note MIDI.
- Advances session schema to 3. Schema-1/2 sessions remain readable for source audio and lead-note data; legacy harmony artifacts are discarded when migrated/saved.
- Keeps live JACK/PipeWire-JACK input/output routing, aubio pitch detection, dry monitoring, recording, offline analysis, session persistence and lead export.
- Reworks the UI into spacious Live and Session workspaces so pitch detection is no longer vertically compressed.

## 0.0.9

Export & Interchange milestone built directly from issued 0.0.8.

- Adds File → Export… with Full Mix, Stems and MIDI export types.
- Adds WAV 32-bit-float and FLAC 24-bit lossless audio output.
- Adds immutable SessionSnapshot export boundaries; exports do not inspect transient live state.
- Uses stored lead/harmony events and never reruns pitch analysis or harmony rules during export.
- Renders Lead, Harmony 1, Harmony 2 and optional captured Live Mix as independent stems.
- Adds Standard MIDI File type-1 output with separate Lead/Harmony tracks and faithful sample-frame timing; 120 BPM is explicitly marked as a default when session tempo is unavailable.
- Adds asynchronous export progress/cancellation and atomic staged finalisation for single files and stem bundles.
- Refuses silent overwrite; replacement is performed only after a complete new artifact exists.
- Keeps Harmony Session schema at 2 and preserves the 0.0.8 live-routing, recording and offline workflows.
- Adds export snapshot/MIDI, filename, orchestration and existing-destination QA.

## 0.0.8

Live playback routing corrective release built directly from issued 0.0.7.

- Adds explicit JACK playback-output selection in the live UI.
- Reports whether the selected output pair actually connected instead of discarding JACK connection errors.
- Preserves selected playback ports in session audio settings when available.
- Keeps the existing live capture, pitch, harmony, recorder, session and offline processing behaviour otherwise unchanged.
- Strengthens native DSP QA with non-zero dry-audio passthrough assertions and adds playback-port pairing tests.

## 0.0.7

Fedora/libsndfile build correction built directly from issued 0.0.6.

- Fixes a real Fedora compilation failure in `engine/src/recorder.hpp`.
- Removes the incorrect local forward declaration `struct SNDFILE_tag` / `typedef ... SNDFILE`.
- Includes libsndfile's canonical public `<sndfile.h>` declaration instead, matching libsndfile 1.2.x where `SNDFILE` is an opaque `sf_private_tag`.
- Makes no recording, session, live DSP, harmony, offline-analysis, UI, or export behaviour change.
- Retains the complete 0.0.6 Offline Analysis & Reharmonising feature set unchanged.

## 0.0.6

Offline Analysis & Reharmonising milestone built directly from the issued 0.0.5 source.

- Preserves the approved logo and existing live JACK/PipeWire-JACK engine, aubio live pitch path, harmony engine, Rubber Band vocal DSP and session recorder.
- Adds a separate `dodo-pad-offline` native executable so imported-file analysis/rendering cannot block or destabilise the realtime live engine.
- Adds libsamplerate for imported-file working-rate conversion.
- Adds WAV/FLAC import, mono 32-bit-float session normalisation and persistent source provenance.
- Adds offline aubio analysis with 8192/512 analysis geometry, raw pitch JSONL and look-ahead note segmentation.
- Reuses the existing native harmony engine for offline arrangements and the existing vocal-DSP library for aligned preview renders.
- Adds explicit Reharmonise using persisted note analysis; pitch detection is not repeated for style/key changes.
- Preserves an original live arrangement before the first explicit reharmonisation of a live-recorded session.
- Adds Qt asynchronous progress/cancel controls, internal preview playback and a compact lead/harmony event table.
- Advances the Harmony Session format to schema 2 while retaining read compatibility with schema 1 from 0.0.5.
- Adds schema-migration/offline-session model tests and builds/tests both native executables from the standard build script.
- Formal audio/stem/MIDI/MusicXML exports, note editing and visualisation remain outside this release.

## 0.0.5

Harmony Session recording/persistence milestone built directly from the issued 0.0.4 source.

- Preserves the approved logo and the established JACK/PipeWire-JACK capture, aubio 4096/512 pitch path, stabiliser, native harmony engine and Rubber Band two-voice live DSP.
- Adds libsndfile as the recording/file-I/O dependency.
- Adds a dedicated native recorder worker and preallocated SPSC recording buffers; the JACK callback only copies dry/live-mix PCM and performs no disk I/O or blocking.
- Records the authoritative dry microphone to 32-bit float WAV and optionally records the stereo live mix.
- Recorder overflow or disk-write failure terminates recording rather than blocking/disrupting live audio.
- Adds recording duration/error telemetry and automatic finalisation when live audio is stopped.
- Adds schema-versioned Harmony Sessions (`schema_version: 1`) with ordinary transparent directory layout.
- Stores detected lead-note segments with sample-frame timing.
- Stores resolved harmony segments with voice, target MIDI/note, interval, style, rule and decision id.
- Persists key/mode/style plus live audio/formant/monitoring settings.
- Adds New Session, Open Session, Save Session and Save Session As, with unsaved-session indication.
- Reopening a session restores settings and displays the saved lead/harmony summary; playback and reharmonising are deliberately deferred.
- Adds native recorder smoke coverage and a Python session-model round-trip test.
- Offline harmonising, visualisation, notation and exports remain outside this release.

## 0.0.4

Audible-harmony milestone built directly from the proven 0.0.3 source.

- Preserves the approved logo and the working JACK/PipeWire-JACK capture, aubio 4096/512 pitch path, stabiliser, acquisition telemetry, key/mode selection and 0.0.3 native harmony engine.
- Adds Rubber Band 4.x (`RubberBandLiveShifter`) as the only new runtime DSP dependency.
- Adds two preallocated mono live shifter instances, one for each existing harmony voice.
- Converts existing structured `HarmonyEvent` semitone intervals into realtime pitch ratios.
- Adds formant preservation by default with a live user toggle.
- Adds Dry and Harmony level controls plus independent Harmony 1 / Harmony 2 mute controls.
- Adds 20 ms fade-in/fade-out and target-change fade-down/fade-up so generated voices do not hard-switch between harmony notes.
- Adds Low-latency lead and Aligned mix monitoring modes.
- Adds preallocated dry-delay and fixed-size block-adapter buffers; the JACK callback performs no file I/O, IPC, GUI work, ordinary locking or runtime allocation.
- Adds stereo JACK output ports and best-effort automatic connection to the first physical playback pair on Start.
- Adds conservative DSP latency telemetry using Rubber Band start delay plus one adapter block.
- Adds audio-math unit coverage for semitone ratios, fades and output clamping. Existing harmony tests remain unchanged and passing.
- Keeps assert-based native tests active under the Release build (`-UNDEBUG`) so CTest executes real assertions.
- Recording, sessions, offline harmonising, visualisation, notation and exports remain outside this release.

## 0.0.3

First normal numeric release after the initial 0.0.1 experimental pair; built directly from the working 0.0.1-exp2 pitch baseline.

- Preserves the approved logo, PySide6 shell, JACK/PipeWire-JACK capture, physical input selection, aubio 4096/512 pitch path, stabilisation, acquisition telemetry and XRUN reporting.
- Adds a dependency-free native C++ harmony engine after stable-note recognition; the realtime JACK callback remains unchanged in responsibility.
- Adds selectable key (12 pitch classes), Major / natural Minor mode and four styles: Third Above, Third Below, Third + Fifth and Close 3-Part.
- Generates diatonic scale-degree harmonies instead of fixed chromatic shifts.
- Adds previous-voice continuity for register selection and close voicing.
- Adds structured HarmonyEvent data with decision id, voice id, lead/target MIDI note, semitone interval, style id and rule id.
- Explicitly produces no harmony for a stable lead note outside the selected scale rather than guessing.
- Displays up to two live harmony-note decisions beside the detected lead note.
- Adds standalone harmony-engine unit coverage and runs it from the native build script.
- Audible harmony synthesis, recording, offline analysis, visualisation, notation and exports remain outside this release.

## 0.0.1-exp2

Corrective live-pitch release based directly on exp1.

- Retains the working JACK/PipeWire-JACK capture path, physical input selection, UI and approved identity.
- Fixes exp1 over-gating that could leave real microphone input permanently at `Listening…` despite active PCM.
- Expands the aubio analysis window from 2048/256 to 4096/512 samples for more reliable vocal fundamentals.
- Makes aubio candidate selection permissive (`yinfft` tolerance 0.30) and sets the aubio silence threshold explicitly.
- Removes the duplicate hard confidence rejection from the stabiliser; lower-confidence candidates now require longer temporal persistence instead.
- Exposes raw Hz/confidence in engine telemetry and shows `Acquiring … Hz` while stabilisation is pending, so pitch-analysis failures are no longer opaque.
- Keeps harmony generation/audio, recording, asynchronous analysis, visualisation, notation and export outside this corrective scope.

## 0.0.1-exp1

First experimental source release.

- Launches the approved singing-dodo / dark-notebook identity.
- Adds a PySide6 live pitch UI.
- Adds a separate C++17 JACK audio engine.
- Adds aubio `yinfft` pitch detection on a non-realtime worker.
- Adds level/confidence gating, median smoothing, note-change persistence, release persistence and extra octave-jump confirmation.
- Adds JACK physical capture-port selection and XRUN reporting.
- Keeps harmony generation, recording, asynchronous analysis and export outside exp1 by design.
