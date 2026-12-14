from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "dodo_pad"


def main() -> None:
    manifest = json.loads((ROOT / "suite-pythoine-component.json").read_text(encoding="utf-8"))
    assert manifest["component_kind"] == "editor"
    assert manifest["capabilities"] == {"routing": True, "open": True, "create": True}
    assert manifest["extensions"] == [".wav", ".flac"]

    launcher = (ROOT / "main.py").read_text(encoding="utf-8")
    app = (PACKAGE / "app.py").read_text(encoding="utf-8")
    assert "return app_main(args)" in launcher
    assert "def main(argv: list[str] | None = None)" in app
    assert "def open_routed_recording(self, source: Path)" in app
    assert "def _open_recording_path(self, source: Path) -> bool" in app
    assert 'source.suffix.casefold() not in {".wav", ".flac"}' in app
    assert 'path.suffix.casefold() in {".wav", ".flac"}' in app


if __name__ == "__main__":
    main()
