from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Iterable

from .native_cache import cached_helper_path

APP_ID = "dodo-pad"


def _helper_filename(name: str) -> str:
    if os.name == "nt" and not name.lower().endswith(".exe"):
        return name + ".exe"
    return name


def _dedupe(paths: Iterable[Path]) -> list[Path]:
    seen: set[str] = set()
    result: list[Path] = []
    for path in paths:
        key = os.fspath(path)
        if key in seen:
            continue
        seen.add(key)
        result.append(path)
    return result


def native_helper_candidates(
    name: str,
    *,
    module_root: Path | None = None,
    executable: Path | None = None,
    frozen_root: Path | None = None,
    prefix: Path | None = None,
    appdir: Path | None = None,
    flatpak_root: Path | None = None,
    cache_home: Path | None = None,
    platform_tag: str | None = None,
) -> list[Path]:
    """Return generic runtime candidates for an application-owned native helper.

    The order covers development/source, PyInstaller extraction/OneDir, normal
    installed prefixes, AppImage mounts and Flatpak-style /app prefixes.  The
    function is pure enough for layout simulation in QA and never depends on
    the current working directory.
    """
    filename = _helper_filename(name)
    module_root = Path(module_root or Path(__file__).resolve().parent)
    executable = Path(executable or sys.executable).resolve()
    prefix = Path(prefix or sys.prefix).resolve()
    if frozen_root is None:
        raw_meipass = getattr(sys, "_MEIPASS", None)
        frozen_root = Path(raw_meipass).resolve() if raw_meipass else None
    if appdir is None:
        raw_appdir = os.environ.get("APPDIR")
        appdir = Path(raw_appdir).resolve() if raw_appdir else None
    if flatpak_root is None and os.environ.get("FLATPAK_ID"):
        flatpak_root = Path("/app")

    candidates: list[Path] = []

    if frozen_root is not None:
        candidates.extend([
            frozen_root / filename,
            frozen_root / "bin" / filename,
            frozen_root / "libexec" / APP_ID / filename,
        ])

    exe_dir = executable.parent
    candidates.extend([
        exe_dir / filename,
        exe_dir / "bin" / filename,
        exe_dir / "libexec" / APP_ID / filename,
        exe_dir.parent / "libexec" / APP_ID / filename,
        prefix / "bin" / filename,
        prefix / "libexec" / APP_ID / filename,
    ])

    if appdir is not None:
        candidates.extend([
            appdir / "usr" / "bin" / filename,
            appdir / "usr" / "libexec" / APP_ID / filename,
        ])

    if flatpak_root is not None:
        candidates.extend([
            flatpak_root / "bin" / filename,
            flatpak_root / "libexec" / APP_ID / filename,
        ])

    candidates.append(cached_helper_path(
        name,
        package_root=module_root,
        cache_home=cache_home,
        platform_tag=platform_tag,
    ))
    candidates.extend([
        module_root / "native" / "build" / filename,
        module_root / "native" / filename,
    ])

    return _dedupe(candidates)


def resolve_native_helper(
    name: str,
    env_var: str,
    *,
    candidates: Iterable[Path] | None = None,
) -> Path | None:
    override = os.environ.get(env_var)
    if override:
        path = Path(override).expanduser()
        return path if path.is_file() and os.access(path, os.X_OK) else None
    search = list(candidates) if candidates is not None else native_helper_candidates(name)
    for candidate in search:
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate
    return None


def export_worker_command(
    snapshot_path: Path,
    specification_path: Path,
    *,
    frozen: bool | None = None,
    executable: Path | None = None,
    main_path: Path | None = None,
) -> tuple[str, list[str]]:
    """Return the command used to launch the isolated export worker.

    Frozen builds re-enter the application executable with an internal mode;
    source/Portable Python runs execute the canonical root main.py.  No frozen
    layout assumes that sys.executable is an external Python interpreter.
    """
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    executable = Path(executable or sys.executable).resolve()
    if main_path is None:
        main_path = Path(__file__).resolve().parent.parent / "main.py"

    worker_args = ["--export-worker", str(snapshot_path), str(specification_path)]
    if frozen:
        return str(executable), worker_args
    return str(executable), [str(Path(main_path).resolve()), *worker_args]
