"""
Top-level application window with two tabs:
  • Enrol Master Photo
  • Recognise in Photo
"""
from __future__ import annotations

from PyQt6.QtWidgets import QMainWindow, QStatusBar, QTabWidget

from app.ui.enrollment_view import EnrollmentView
from app.ui.recognition_view import RecognitionView
from app.ui.translations_view import TranslationsView


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("LBLF Face Recognition — Historical Photos")
        self.setMinimumSize(1100, 720)

        self._tabs = QTabWidget()
        self._tabs.addTab(EnrollmentView(), "Enrol Master Photo")
        self._tabs.addTab(TranslationsView(), "Manage Translations")
        self._tabs.addTab(RecognitionView(), "Recognise in Photo")
        self.setCentralWidget(self._tabs)

        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage(
            "Ready.  On first use, face models will be downloaded automatically (~300 MB)."
        )
