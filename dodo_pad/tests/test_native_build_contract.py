from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "dodo_pad"
SCRIPT = PACKAGE / "native" / "build-native.sh"


def main() -> None:
    assert SCRIPT.is_file()
    assert os.access(SCRIPT, os.X_OK)
    assert not (PACKAGE / "engine" / "CMakeLists.txt").exists()
    assert not any(ROOT.rglob("CMakeLists.txt"))

    result = subprocess.run([str(SCRIPT), "--help"], text=True, capture_output=True, check=False)
    assert result.returncode == 0, result.stderr
    assert "XDG cache" in result.stdout
    assert "DESTDIR" in result.stdout
    assert "libexec/dodo-pad" in result.stdout
    assert "dodo-pad-engine" in result.stdout
    assert "dodo-pad-offline" in result.stdout

    text = SCRIPT.read_text()
    for module in ("jack", "aubio", "sndfile", "samplerate"):
        assert f'pkg-config --exists "$module"' in text or module in text
    assert "cmake" not in text.lower()

    # Ensure source helper lookup prefers the content-keyed XDG build output while retaining legacy source-build compatibility.
    from dodo_pad.runtime_paths import native_helper_candidates
    with tempfile.TemporaryDirectory() as td:
        module_root = Path(td) / "dodo_pad"
        candidates = native_helper_candidates(
            "dodo-pad-engine",
            module_root=module_root,
            executable=Path(td) / "dodo-pad",
            frozen_root=None,
            prefix=Path(td) / "prefix",
            appdir=None,
            flatpak_root=None,
            cache_home=Path(td) / "cache",
            platform_tag="linux-test",
        )
        assert any((Path(td) / "cache") in path.parents for path in candidates)
        assert module_root / "native" / "build" / "dodo-pad-engine" in candidates


if __name__ == "__main__":
    main()
