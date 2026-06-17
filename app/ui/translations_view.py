"""
Translations tab — manage English translations for enrolled Hebrew names.

Shows a row per enrolled person with:
  • Hebrew name (read-only label)
  • English name (editable QLineEdit)

Saving updates name_en in annotations.json without touching bboxes or embeddings.
The tab refreshes automatically when it becomes visible.
"""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.data.annotation_store import load_annotations, save_annotations


class TranslationsView(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._fields: list[tuple[str, QLineEdit]] = []  # (person_id, lineedit)
        self._setup_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        header = QLabel(
            "Add or correct the English translation for each enrolled person.\n"
            "These names are used on saved annotated images (when language is set to 'en')\n"
            "and in the English blog caption."
        )
        header.setWordWrap(True)
        root.addWidget(header)

        # Scrollable form area
        self._form_widget = QWidget()
        self._form_layout = QFormLayout(self._form_widget)
        self._form_layout.setSpacing(8)
        self._form_layout.setLabelAlignment(
            self._form_layout.labelAlignment()
        )

        scroll = QScrollArea()
        scroll.setWidget(self._form_widget)
        scroll.setWidgetResizable(True)
        scroll.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        root.addWidget(scroll, stretch=1)

        self._save_btn = QPushButton("Save Translations")
        self._save_btn.clicked.connect(self._save)
        root.addWidget(self._save_btn)

        self._status_label = QLabel("")
        root.addWidget(self._status_label)

    # ------------------------------------------------------------------
    # Populate / refresh
    # ------------------------------------------------------------------

    def refresh(self) -> None:
        """Reload from annotations.json. Called when the tab becomes active."""
        # Clear existing rows
        while self._form_layout.rowCount():
            self._form_layout.removeRow(0)
        self._fields.clear()

        data = load_annotations()
        people = data.get("people", [])

        if not people:
            self._form_layout.addRow(QLabel("No people enrolled yet. Use the 'Enrol Master Photo' tab first."))
            self._save_btn.setEnabled(False)
            return

        self._save_btn.setEnabled(True)
        for person in people:
            hebrew = person.get("name", "")
            english = person.get("name_en", "")

            label = QLabel(hebrew)
            label.setMinimumWidth(180)

            edit = QLineEdit(english)
            edit.setPlaceholderText("English name…")
            edit.setMinimumWidth(240)

            self._form_layout.addRow(label, edit)
            self._fields.append((person["id"], edit))

        self._status_label.setText("")

    # ------------------------------------------------------------------
    # Save
    # ------------------------------------------------------------------

    def _save(self) -> None:
        data = load_annotations()
        id_to_person = {p["id"]: p for p in data.get("people", [])}

        for person_id, edit in self._fields:
            if person_id in id_to_person:
                id_to_person[person_id]["name_en"] = edit.text().strip()

        save_annotations(data)
        self._status_label.setText("Saved.")

    # ------------------------------------------------------------------
    # Auto-refresh when tab is shown
    # ------------------------------------------------------------------

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.refresh()
