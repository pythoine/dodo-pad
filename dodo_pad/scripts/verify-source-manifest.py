#!/usr/bin/env python3
"""Verify DoDo Pad's authoritative complete-tree SHA-256 manifest."""

from __future__ import annotations

import hashlib
from pathlib import Path, PurePosixPath
import sys

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "dodo_pad" / "SOURCE_MANIFEST.sha256"


def _excluded(path: Path) -> bool:
    rel = path.relative_to(ROOT)
    parts = rel.parts
    if rel.as_posix() == "dodo_pad/SOURCE_MANIFEST.sha256":
        return True
    if ".venv" in parts or "__pycache__" in parts:
        return True
    if len(parts) >= 3 and parts[0] == "dodo_pad" and parts[1] == "native" and parts[2] == "build":
        return True
    return path.suffix == ".pyc"


def _issued_files() -> set[str]:
    return {
        path.relative_to(ROOT).as_posix()
        for path in ROOT.rglob("*")
        if path.is_file() and not _excluded(path)
    }


def _digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def verify() -> list[str]:
    errors: list[str] = []
    if not MANIFEST.is_file():
        return ["SOURCE_MANIFEST.sha256 is missing"]

    entries: dict[str, str] = {}
    for number, raw in enumerate(MANIFEST.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        if "  " not in raw:
            errors.append(f"line {number}: invalid manifest syntax")
            continue
        digest, rel_text = raw.split("  ", 1)
        if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
            errors.append(f"line {number}: invalid SHA-256")
            continue
        posix = PurePosixPath(rel_text)
        if posix.is_absolute() or ".." in posix.parts or rel_text != posix.as_posix():
            errors.append(f"line {number}: unsafe or ambiguous path {rel_text!r}")
            continue
        if rel_text in entries:
            errors.append(f"line {number}: duplicate path {rel_text}")
            continue
        entries[rel_text] = digest

    issued = _issued_files()
    listed = set(entries)
    for rel in sorted(issued - listed):
        errors.append(f"unlisted issued file: {rel}")
    for rel in sorted(listed - issued):
        errors.append(f"manifest entry missing from source tree: {rel}")

    for rel in sorted(issued & listed):
        actual = _digest(ROOT / Path(*PurePosixPath(rel).parts))
        if actual != entries[rel]:
            errors.append(f"digest mismatch: {rel}")
    return errors


def main() -> int:
    errors = verify()
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print("SOURCE_MANIFEST.sha256: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
