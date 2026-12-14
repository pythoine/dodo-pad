from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    documentation = ROOT / "dodo_pad" / "docs" / "Documentation.md"
    license_file = ROOT / "LICENSE"

    assert documentation.is_file()
    assert license_file.is_file()
    assert "GNU GENERAL PUBLIC LICENSE" in license_file.read_text(encoding="utf-8")
    assert "Version 3, 29 June 2007" in license_file.read_text(encoding="utf-8")
    assert "Current release: **0.3.2**" in readme
    assert "GNU General Public License v3.0 or later" in readme
    assert "See `LICENSE` for the complete licence text." in readme
    assert not (ROOT / "dodo_pad" / "LICENSE").exists()
    assert not (ROOT / "dodo_pad" / "requirements.txt").exists()
    assert not list(ROOT.rglob("requirements.txt"))

    links = [
        "- DoDo Pad: <https://github.com/pythoine/dodo-pad>",
        "- Issues: <https://github.com/pythoine/dodo-pad/issues>",
        "- Suite Pythoine: <https://github.com/pythoine/suite>",
        "- Publisher: <https://github.com/brunonlinespace>",
    ]
    positions = [readme.index(link) for link in links]
    assert positions == sorted(positions)
    assert readme.count("## Links") == 1


if __name__ == "__main__":
    main()
