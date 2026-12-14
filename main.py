#!/usr/bin/env python3
"""Canonical DoDo Pad Portable/freezer entry point."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def _component_manifest() -> dict[str, object]:
    path = Path(__file__).resolve().with_name("suite-pythoine-component.json")
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise RuntimeError("Invalid component manifest")
    return data


def _version_line() -> str:
    manifest = _component_manifest()
    name = manifest.get("name")
    version = manifest.get("version")
    if not isinstance(name, str) or not name:
        raise RuntimeError("Component manifest has no valid name")
    if not isinstance(version, str) or not version:
        raise RuntimeError("Component manifest has no valid version")
    return f"{name} {version}"


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["--version"]:
        print(_version_line())
        return 0

    if args and args[0] == "--export-worker":
        from dodo_pad.export_worker import main as export_worker_main
        return export_worker_main(args[1:])

    # Defer all GUI/runtime dependencies until after the dependency-free
    # version interface has been handled.
    from dodo_pad.app import main as app_main

    return app_main(args)


if __name__ == "__main__":
    raise SystemExit(main())
