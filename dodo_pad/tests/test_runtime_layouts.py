from __future__ import annotations

import os
import tempfile
from pathlib import Path

from dodo_pad.runtime_paths import export_worker_command, native_helper_candidates, resolve_native_helper


def _touch_exec(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\nexit 0\n")
    path.chmod(0o755)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="DoDo Pad runtime ") as td:
        root = Path(td)
        source = root / "source tree" / "dodo_pad"
        exe = root / "onedir" / "dodo-pad"
        prefix = root / "installed prefix"
        frozen = root / "_MEI12345"
        appdir = root / "DoDo.AppDir"
        flatpak = root / "app"
        cache_home = root / "xdg-cache"

        candidates = native_helper_candidates(
            "dodo-pad-engine",
            module_root=source,
            executable=exe,
            frozen_root=frozen,
            prefix=prefix,
            appdir=appdir,
            flatpak_root=flatpak,
            cache_home=cache_home,
            platform_tag="linux-test",
        )
        cached = next(path for path in candidates if cache_home in path.parents)
        expected = {
            cached,
            source / "native" / "build" / "dodo-pad-engine",
            frozen / "libexec" / "dodo-pad" / "dodo-pad-engine",
            exe.parent.parent / "libexec" / "dodo-pad" / "dodo-pad-engine",
            prefix / "libexec" / "dodo-pad" / "dodo-pad-engine",
            appdir / "usr" / "libexec" / "dodo-pad" / "dodo-pad-engine",
            flatpak / "libexec" / "dodo-pad" / "dodo-pad-engine",
        }
        assert expected.issubset(set(candidates))
        assert all(path.is_absolute() for path in candidates)

        for target in expected:
            _touch_exec(target)
            try:
                assert resolve_native_helper(
                    "dodo-pad-engine",
                    "DODO_PAD_ENGINE",
                    candidates=native_helper_candidates(
                        "dodo-pad-engine",
                        module_root=source,
                        executable=exe,
                        frozen_root=frozen,
                        prefix=prefix,
                        appdir=appdir,
                        flatpak_root=flatpak,
                        cache_home=cache_home,
                        platform_tag="linux-test",
                    ),
                ) is not None
            finally:
                target.unlink()

        override = root / "custom helper"
        _touch_exec(override)
        old = os.environ.get("DODO_PAD_ENGINE")
        os.environ["DODO_PAD_ENGINE"] = str(override)
        try:
            assert resolve_native_helper("dodo-pad-engine", "DODO_PAD_ENGINE") == override
        finally:
            if old is None:
                os.environ.pop("DODO_PAD_ENGINE", None)
            else:
                os.environ["DODO_PAD_ENGINE"] = old

        snap = root / "snapshot.json"
        spec = root / "spec.json"
        source_program, source_args = export_worker_command(
            snap, spec,
            frozen=False,
            executable=Path("/usr/bin/python3"),
            main_path=source.parent / "main.py",
        )
        assert source_program == str(Path("/usr/bin/python3").resolve())
        assert source_args == [str((source.parent / "main.py").resolve()), "--export-worker", str(snap), str(spec)]
        assert "-m" not in source_args

        frozen_program, frozen_args = export_worker_command(
            snap, spec,
            frozen=True,
            executable=root / "DoDo Pad",
        )
        assert frozen_program == str((root / "DoDo Pad").resolve())
        assert frozen_args == ["--export-worker", str(snap), str(spec)]
        assert "-m" not in frozen_args


if __name__ == "__main__":
    main()
