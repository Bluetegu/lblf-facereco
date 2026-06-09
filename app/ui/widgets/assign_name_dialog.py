"""
Dialog for assigning (or correcting) a name on a recognised face.

Features
--------
- Autocompletes from the list of enrolled people (Hebrew names).
- When an enrolled name is confirmed, role and name_en are auto-filled
  from that person's enrollment record.
- If the user types a brand-new name it is accepted as a label for this
  photo only (not added to the enrolled set).
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCompleter,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPushButton,
)


class AssignNameDialog(QDialog):
    def __init__(
        self,
        parent=None,
        current_name: str = "",
        enrolled_people: list | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Assign Person")
        self.setModal(True)
        self.setMinimumWidth(360)

        self._enrolled_people = enrolled_people or []
        # Map Hebrew name → full person record for quick lookup
        self._name_map: dict[str, dict] = {
            p["name"]: p for p in self._enrolled_people
        }
        self._mark_unknown = False

        layout = QFormLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 16, 16, 12)

        hint = QLabel("Type or select a name from the enrolled list:")
        hint.setWordWrap(True)
        layout.addRow(hint)

        self._name_edit = QLineEdit(current_name)
        self._name_edit.setPlaceholderText("Type name…")
        self._name_edit.selectAll()

        # Completer on enrolled Hebrew names, contains-style matching
        enrolled_names = [p["name"] for p in self._enrolled_people]
        completer = QCompleter(enrolled_names, self)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self._name_edit.setCompleter(completer)

        layout.addRow("Name", self._name_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        unknown_btn = QPushButton("Mark as Unknown")
        unknown_btn.setToolTip("Reset this face to Unknown")
        unknown_btn.clicked.connect(self._on_mark_unknown)
        buttons.addButton(unknown_btn, QDialogButtonBox.ButtonRole.ResetRole)

        layout.addRow(buttons)

    # ------------------------------------------------------------------
    # Public properties
    # ------------------------------------------------------------------

    @property
    def name(self) -> str:
        return self._name_edit.text().strip()

    @property
    def role(self) -> str:
        """Role from the enrolled profile, or empty string for new names."""
        person = self._name_map.get(self.name)
        return person.get("role", "") if person else ""

    @property
    def name_en(self) -> str:
        """English translation from the enrolled profile, or empty for new names."""
        person = self._name_map.get(self.name)
        return person.get("name_en", "") if person else ""

    @property
    def is_enrolled(self) -> bool:
        """True when the entered name matches an enrolled person."""
        return self.name in self._name_map

    @property
    def mark_unknown(self) -> bool:
        """True when the user clicked 'Mark as Unknown'."""
        return self._mark_unknown

    # ------------------------------------------------------------------
    # Private slots
    # ------------------------------------------------------------------

    def _on_mark_unknown(self) -> None:
        self._mark_unknown = True
        self.accept()
