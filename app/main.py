"""
Application entry point.
Run from the project root with:
    python run.py          (convenience wrapper)
    python -m app.main     (module invocation)
"""
from __future__ import annotations

import sys
from pathlib import Path

# Ensure the project root is on sys.path when this file is run directly.
_project_root = Path(__file__).parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from PyQt6.QtWidgets import QApplication

from app.ui.main_window import MainWindow


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("LBLF Face Recognition")
    app.setOrganizationName("LBLF")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
