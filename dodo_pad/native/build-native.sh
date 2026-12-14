#!/usr/bin/env bash
set -euo pipefail

PACKAGE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROOT="$(cd "$PACKAGE/.." && pwd)"
NATIVE="$PACKAGE/native"
if [[ -n "${DODO_PAD_NATIVE_BUILD_DIR:-}" ]]; then
    BUILD_DIR="$DODO_PAD_NATIVE_BUILD_DIR"
else
    BUILD_DIR="$(python3 "$PACKAGE/native_cache.py" --print-build-dir)"
fi
DESTDIR_VALUE="${DESTDIR:-}"
PREFIX_VALUE="${PREFIX:-/usr}"
DO_INSTALL=0
RUN_TESTS=1

usage() {
    cat <<'USAGE'
Usage: build-native.sh [--install] [--destdir DIR] [--prefix PREFIX] [--build-dir DIR] [--skip-tests]

Build DoDo Pad's two application-owned C++17 helpers directly with c++ and pkg-config.
By default outputs are written to DoDo Pad's content-keyed XDG cache.

The cache path changes only when the native source/build inputs or platform change.

Packaging example:
  DESTDIR="$APPDIR" PREFIX=/usr ./dodo_pad/native/build-native.sh --install

This installs:
  $DESTDIR$PREFIX/libexec/dodo-pad/dodo-pad-engine
  $DESTDIR$PREFIX/libexec/dodo-pad/dodo-pad-offline
USAGE
}

while (($#)); do
    case "$1" in
        --install) DO_INSTALL=1 ;;
        --destdir)
            shift; [[ $# -gt 0 ]] || { echo "--destdir requires a value" >&2; exit 2; }
            DESTDIR_VALUE="$1"; DO_INSTALL=1 ;;
        --prefix)
            shift; [[ $# -gt 0 ]] || { echo "--prefix requires a value" >&2; exit 2; }
            PREFIX_VALUE="$1" ;;
        --build-dir)
            shift; [[ $# -gt 0 ]] || { echo "--build-dir requires a value" >&2; exit 2; }
            BUILD_DIR="$1" ;;
        --skip-tests) RUN_TESTS=0 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
    esac
    shift
done

command -v c++ >/dev/null 2>&1 || { echo "C++ compiler 'c++' not found" >&2; exit 1; }
command -v pkg-config >/dev/null 2>&1 || { echo "pkg-config not found" >&2; exit 1; }

for module in jack aubio sndfile samplerate; do
    pkg-config --exists "$module" || {
        echo "Required native development module '$module' was not found by pkg-config" >&2
        exit 1
    }
done

mkdir -p "$BUILD_DIR"

COMMON=( -std=c++17 -O2 -DNDEBUG -Wall -Wextra -Wpedantic -pthread )
mapfile -t JACK_AUBIO_SNDFILE_CFLAGS < <(pkg-config --cflags jack aubio sndfile | xargs -n1 printf '%s\n')
mapfile -t JACK_AUBIO_SNDFILE_LIBS < <(pkg-config --libs jack aubio sndfile | xargs -n1 printf '%s\n')
mapfile -t OFFLINE_CFLAGS < <(pkg-config --cflags aubio sndfile samplerate | xargs -n1 printf '%s\n')
mapfile -t OFFLINE_LIBS < <(pkg-config --libs aubio sndfile samplerate | xargs -n1 printf '%s\n')
mapfile -t SNDFILE_CFLAGS < <(pkg-config --cflags sndfile | xargs -n1 printf '%s\n')
mapfile -t SNDFILE_LIBS < <(pkg-config --libs sndfile | xargs -n1 printf '%s\n')

c++ "${COMMON[@]}" "${JACK_AUBIO_SNDFILE_CFLAGS[@]}" \
    -I"$NATIVE/engine" \
    "$NATIVE/engine/main.cpp" "$NATIVE/engine/recorder.cpp" \
    -o "$BUILD_DIR/dodo-pad-engine" \
    "${JACK_AUBIO_SNDFILE_LIBS[@]}"

c++ "${COMMON[@]}" "${OFFLINE_CFLAGS[@]}" \
    "$NATIVE/offline/offline_processor.cpp" \
    -o "$BUILD_DIR/dodo-pad-offline" \
    "${OFFLINE_LIBS[@]}"

if (( RUN_TESTS )); then
    c++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -pthread -UNDEBUG \
        "${SNDFILE_CFLAGS[@]}" -I"$NATIVE/engine" \
        "$PACKAGE/tests/recorder_tests.cpp" "$NATIVE/engine/recorder.cpp" \
        -o "$BUILD_DIR/dodo-recorder-tests" \
        "${SNDFILE_LIBS[@]}"
    "$BUILD_DIR/dodo-recorder-tests"

    PYTHONPATH="$ROOT" python3 "$PACKAGE/tests/test_session_model.py"
    PYTHONPATH="$ROOT" python3 "$PACKAGE/tests/test_offline_session_model.py"
    PYTHONPATH="$ROOT" python3 "$PACKAGE/tests/test_output_pairing.py"
    PYTHONPATH="$ROOT" python3 "$PACKAGE/tests/test_export_model.py"
    PYTHONPATH="$ROOT" python3 "$PACKAGE/tests/test_export_worker_orchestration.py"
    PYTHONPATH="$ROOT" python3 "$PACKAGE/tests/test_runtime_layouts.py"
    PYTHONPATH="$ROOT" python3 "$PACKAGE/tests/test_native_build_contract.py"
    PYTHONPATH="$ROOT" python3 "$PACKAGE/tests/test_visualisation_contract.py"
    PYTHONPATH="$ROOT" python3 "$PACKAGE/tests/test_universal_contract.py"
fi

if (( DO_INSTALL )); then
    case "$PREFIX_VALUE" in
        /*) ;;
        *) echo "--prefix/PREFIX must be an absolute installation prefix" >&2; exit 2 ;;
    esac
    install_dir="${DESTDIR_VALUE}${PREFIX_VALUE}/libexec/dodo-pad"
    install -d "$install_dir"
    install -m 0755 "$BUILD_DIR/dodo-pad-engine" "$install_dir/dodo-pad-engine"
    install -m 0755 "$BUILD_DIR/dodo-pad-offline" "$install_dir/dodo-pad-offline"
    printf 'Installed native helpers to: %s\n' "$install_dir"
fi

printf '\nBuilt live engine: %s\nBuilt offline processor: %s\n' \
    "$BUILD_DIR/dodo-pad-engine" "$BUILD_DIR/dodo-pad-offline"
