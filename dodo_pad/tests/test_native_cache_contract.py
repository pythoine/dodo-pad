from __future__ import annotations

import os
import tempfile
from pathlib import Path

from dodo_pad.native_cache import native_build_key, native_cache_dir, xdg_cache_home


def _write_native_tree(root: Path, marker: str = "same") -> None:
    package = root / "dodo_pad"
    (package / "native" / "engine").mkdir(parents=True)
    (package / "native" / "offline").mkdir(parents=True)
    (package / "native_cache.py").write_text("cache contract\n", encoding="utf-8")
    (package / "native" / "build-native.sh").write_text("#!/bin/sh\n" + marker + "\n", encoding="utf-8")
    (package / "native" / "engine" / "main.cpp").write_text("engine " + marker, encoding="utf-8")
    (package / "native" / "offline" / "offline_processor.cpp").write_text("offline " + marker, encoding="utf-8")


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="dodo-xdg-") as td:
        root = Path(td)
        cache = root / "cache home"
        source_a = root / "source-a"
        source_b = root / "source-b"
        _write_native_tree(source_a)
        _write_native_tree(source_b)

        env = {"XDG_CACHE_HOME": str(cache)}
        assert xdg_cache_home(env=env, home=root / "home") == cache
        assert xdg_cache_home(env={"XDG_CACHE_HOME": "relative"}, home=root / "home") == (root / "home" / ".cache")

        key_a = native_build_key(package_root=source_a / "dodo_pad", platform_tag="linux-test")
        key_b = native_build_key(package_root=source_b / "dodo_pad", platform_tag="linux-test")
        assert key_a == key_b, "identical native sources must reuse the same cache key"

        build_dir = native_cache_dir(
            package_root=source_a / "dodo_pad",
            cache_home=cache,
            platform_tag="linux-test",
        )
        assert build_dir == cache / "dodo-pad" / "native" / key_a

        # A non-native source/version file must not affect the native cache key.
        (source_b / "README.md").write_text("new UI release", encoding="utf-8")
        assert native_build_key(package_root=source_b / "dodo_pad", platform_tag="linux-test") == key_a

        # A native source/build change must produce a new cache key.
        (source_b / "dodo_pad" / "native" / "engine" / "main.cpp").write_text("engine changed", encoding="utf-8")
        assert native_build_key(package_root=source_b / "dodo_pad", platform_tag="linux-test") != key_a

        # Platform changes must not reuse a native binary cache.
        assert native_build_key(package_root=source_a / "dodo_pad", platform_tag="linux-other") != key_a


if __name__ == "__main__":
    main()
