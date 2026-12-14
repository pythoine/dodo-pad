from __future__ import annotations

import argparse
import hashlib
import os
import platform
import re
import sys
from pathlib import Path

APP_ID = "dodo-pad"


def _package_root(package_root: Path | None = None) -> Path:
    return Path(package_root or Path(__file__).resolve().parent).resolve()


def xdg_cache_home(*, env: dict[str, str] | None = None, home: Path | None = None) -> Path:
    values = os.environ if env is None else env
    raw = values.get("XDG_CACHE_HOME", "").strip()
    if raw:
        path = Path(raw).expanduser()
        if path.is_absolute():
            return path
    return Path(home or Path.home()).expanduser().resolve() / ".cache"


def _native_inputs(package_root: Path) -> list[Path]:
    candidates = [
        package_root / "native_cache.py",
        package_root / "native" / "build-native.sh",
    ]
    for directory in (package_root / "native" / "engine", package_root / "native" / "offline"):
        if directory.is_dir():
            candidates.extend(sorted(p for p in directory.rglob("*") if p.is_file()))
    return candidates


def _safe_tag(value: str) -> str:
    value = re.sub(r"[^A-Za-z0-9._-]+", "-", value.strip())
    return value.strip("-.") or "unknown"


def native_build_key(
    *,
    package_root: Path | None = None,
    platform_tag: str | None = None,
) -> str:
    root = _package_root(package_root)
    if platform_tag is None:
        platform_tag = f"{sys.platform}-{platform.machine() or 'unknown'}"
    digest = hashlib.sha256()
    digest.update(platform_tag.encode("utf-8"))
    digest.update(b"\0")
    for path in _native_inputs(root):
        rel = path.relative_to(root).as_posix()
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        if path.is_file():
            digest.update(path.read_bytes())
        else:
            digest.update(b"<missing>")
        digest.update(b"\0")
    return f"{_safe_tag(platform_tag)}-{digest.hexdigest()[:16]}"


def native_cache_dir(
    *,
    package_root: Path | None = None,
    cache_home: Path | None = None,
    platform_tag: str | None = None,
) -> Path:
    root = _package_root(package_root)
    base = Path(cache_home).expanduser().resolve() if cache_home is not None else xdg_cache_home()
    return base / APP_ID / "native" / native_build_key(package_root=root, platform_tag=platform_tag)


def cached_helper_path(
    name: str,
    *,
    package_root: Path | None = None,
    cache_home: Path | None = None,
    platform_tag: str | None = None,
) -> Path:
    filename = name + ".exe" if os.name == "nt" and not name.lower().endswith(".exe") else name
    return native_cache_dir(
        package_root=package_root,
        cache_home=cache_home,
        platform_tag=platform_tag,
    ) / filename


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DoDo Pad native helper cache paths")
    parser.add_argument("--print-build-dir", action="store_true")
    parser.add_argument("--print-build-key", action="store_true")
    args = parser.parse_args(argv)
    if args.print_build_dir:
        print(native_cache_dir())
        return 0
    if args.print_build_key:
        print(native_build_key())
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
