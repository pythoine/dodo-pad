from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "dodo_pad"


def main() -> None:
    app = (PACKAGE / "app.py").read_text(encoding="utf-8")

    # Nuxpad Help convention; DoDo-specific Native Components lives under File.
    help_tokens = [
        'QAction("Documentation"',
        'QAction("Keyboard Shortcuts"',
        'QAction("GitHub Repository"',
        'QAction("Raise an Issue"',
        'QAction("About DoDo Pad"',
    ]
    positions = [app.index(token) for token in help_tokens]
    assert positions == sorted(positions)
    assert 'documentation_action.setShortcut(QKeySequence("F1"))' in app
    assert 'https://github.com/pythoine/dodo-pad' in app
    assert 'https://github.com/pythoine/dodo-pad/issues/new' in app
    assert 'QUrl.fromLocalFile' in app
    assert 'source_file.parent.parent / "README.md"' in app
    assert 'The public README.md could not be found' in app
    assert 'docs" / "Documentation.md' not in app
    assert 'native_action = QAction("Native Components…", self)' in app
    assert 'self.file_menu.addAction(native_action)' not in app  # added through ordered File action tuple
    assert 'self.export_action, native_action' in app
    assert 'self.help_menu.addAction(native_action)' not in app
    for icon_call in (
        'documentation_action.setIcon',
        'shortcuts_action.setIcon',
        'repository_action.setIcon',
        'issue_action.setIcon',
        'about_action.setIcon',
    ):
        assert icon_call not in app

    # Nuxpad About dialog convention adapted truthfully for DoDo Pad.
    assert 'dialog.setWindowTitle(f"About — {APP_NAME}")' in app
    assert 'dialog.setMinimumSize(640, 480)' in app
    assert 'pixmap.scaled(112, 112' in app
    assert '<b>Friendly. Fast. Focused.</b>' in app
    assert 'Built with Python, PySide6 and C++17.' in app
    assert 'Copyright © 2026 Bruno Machado' in app
    assert 'href="https://github.com/brunonlinespace/">brunonlinespace</a>' in app
    assert 'Licensed under the GNU General Public License v3 or later.' in app

    # Shortcuts dialog follows the searchable alternating-row Nuxpad pattern.
    assert 'Search commands or shortcuts' in app
    assert 'table.setAlternatingRowColors(True)' in app
    assert 'Keyboard Shortcuts — {APP_NAME}' in app
    assert 'dialog.setObjectName("keyboardShortcutsDialog")' in app
    assert 'category.setObjectName("keyboardShortcutsMenu")' in app
    assert 'QDialog#keyboardShortcutsDialog QTableWidget' in app
    assert 'QDialog#keyboardShortcutsDialog QHeaderView::section' in app
    assert 'self.open_recording_action.setShortcut(QKeySequence("Ctrl+Shift+O"))' in app
    assert 'self.export_action.setShortcut(QKeySequence("Ctrl+E"))' in app
    assert 'self.start_stop_action.setShortcut(QKeySequence("F5"))' in app
    assert 'self.record_stop_action.setShortcut(QKeySequence("Shift+F5"))' in app
    assert "('Live', self.start_stop_action)" in app
    assert "('Live', self.record_stop_action)" in app
    assert 'category.addItems(["All", "File", "Live", "Help"])' in app
    assert 'self.setWindowTitle(f"{name}{marker} — {APP_NAME}")' in app
    assert '__version__} — {name}' not in app


if __name__ == "__main__":
    main()
