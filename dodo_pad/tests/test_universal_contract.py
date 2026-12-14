from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[2]
EXPECTED_VERSION = "0.3.2"
EXPECTED_LINE = f"DoDo Pad {EXPECTED_VERSION}"


class UniversalContractTests(unittest.TestCase):
    def test_dependency_free_version(self):
        result = subprocess.run(
            [sys.executable, "-S", str(ROOT / "main.py"), "--version"],
            cwd=tempfile.gettempdir(),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, EXPECTED_LINE + "\n")
        self.assertEqual(result.stderr, "")

    def test_importing_root_launcher_is_side_effect_free(self):
        code = (
            "import importlib.util; "
            f"p={str(ROOT / 'main.py')!r}; "
            "s=importlib.util.spec_from_file_location('dodo_root_main', p); "
            "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); "
            "print('PySide6' in __import__('sys').modules)"
        )
        result = subprocess.run(
            [sys.executable, "-S", "-c", code],
            cwd=tempfile.gettempdir(),
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertEqual(result.stdout.strip(), "False")

    def test_identity_and_versions_agree(self):
        manifest = json.loads((ROOT / "suite-pythoine-component.json").read_text())
        self.assertEqual(manifest["id"], "dodo-pad")
        self.assertEqual(manifest["name"], "DoDo Pad")
        self.assertEqual(manifest["version"], EXPECTED_VERSION)
        self.assertEqual(manifest["publisher_id"], "brunonlinespace")
        self.assertEqual(manifest["portable_command"], ["main.py"])
        self.assertEqual(manifest["repository"], "https://github.com/pythoine/dodo-pad")
        self.assertEqual(manifest["desktop_id"], "dodo-pad")
        self.assertEqual(manifest["appstream_id"], "io.github.brunonlinespace.dodopad")
        self.assertEqual(manifest["component_kind"], "editor")
        self.assertRegex(manifest["appstream_id"], r"^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_-]+){2,}$")
        self.assertEqual(manifest["capabilities"], {"routing": True, "open": True, "create": True})
        self.assertEqual(manifest["extensions"], [".wav", ".flac"])
        self.assertTrue((ROOT / manifest["icon"]).is_file())

        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
        self.assertEqual(pyproject["project"]["version"], EXPECTED_VERSION)
        self.assertEqual(pyproject["project"]["dependencies"], ["PySide6>=6.8,<7"])
        self.assertFalse((ROOT / "dodo_pad" / "requirements.txt").exists())
        self.assertEqual(len(list(ROOT.rglob("requirements.txt"))), 0)

        init_text = (ROOT / "dodo_pad" / "__init__.py").read_text()
        self.assertIn(f'__version__ = "{EXPECTED_VERSION}"', init_text)
        self.assertFalse((ROOT / "dodo_pad" / "engine" / "CMakeLists.txt").exists())
        native_build = ROOT / "dodo_pad" / "native" / "build-native.sh"
        self.assertTrue(native_build.is_file())
        self.assertTrue(native_build.stat().st_mode & 0o111)
        build_text = native_build.read_text()
        for module in ("jack", "aubio", "sndfile", "samplerate"):
            self.assertIn(module, build_text)
        self.assertIn("libexec/dodo-pad", build_text)
        self.assertNotIn("cmake", build_text.lower())
        self.assertIn("# DoDo Pad", (ROOT / "README.md").read_text())
        self.assertIn(f"Current release: **{EXPECTED_VERSION}**", (ROOT / "README.md").read_text())


    def test_canonical_root_layout(self):
        transient = {"__pycache__", ".pytest_cache", ".venv"}
        entries = {p.name for p in ROOT.iterdir() if p.name not in transient}
        self.assertEqual(entries, {"main.py", "suite-pythoine-component.json", "README.md", "LICENSE", "pyproject.toml", "dodo_pad"})
        self.assertTrue((ROOT / "dodo_pad" / "SOURCE_MANIFEST.sha256").is_file())
        self.assertEqual(len(list(ROOT.rglob("SOURCE_MANIFEST.sha256"))), 1)

    def test_source_manifest_and_tamper_rejection(self):
        verify_script = ROOT / "dodo_pad" / "scripts" / "verify-source-manifest.py"
        clean = subprocess.run([sys.executable, str(verify_script)], text=True, capture_output=True)
        self.assertEqual(clean.returncode, 0, clean.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            copied = Path(tmp) / "source"
            shutil.copytree(ROOT, copied, ignore=shutil.ignore_patterns("build", "__pycache__", "*.pyc", ".venv"))
            target = copied / "dodo_pad" / "__init__.py"
            target.write_text(target.read_text() + "\n# deliberate tamper\n")
            dirty = subprocess.run(
                [sys.executable, str(copied / "dodo_pad" / "scripts" / "verify-source-manifest.py")],
                text=True,
                capture_output=True,
            )
            self.assertNotEqual(dirty.returncode, 0)
            self.assertIn("digest mismatch: dodo_pad/__init__.py", dirty.stderr)


if __name__ == "__main__":
    unittest.main()
