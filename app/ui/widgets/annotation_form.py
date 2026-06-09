"""
Modal dialog for entering / editing a person's Name and Role.
"""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QMessageBox,
)


class AnnotationForm(QDialog):
    def __init__(self, parent=None, name: str = "", role: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle("Annotate Person")
        self.setModal(True)
        self.setMinimumWidth(320)

        layout = QFormLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 16, 16, 12)

        self._name_edit = QLineEdit(name)
        self._name_edit.setPlaceholderText("Full name (required)")
        layout.addRow("Name *", self._name_edit)

        self._role_edit = QLineEdit(role)
        self._role_edit.setPlaceholderText("Role or description (optional)")
        layout.addRow("Role", self._role_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def name(self) -> str:
        return self._name_edit.text().strip()

    @property
    def role(self) -> str:
        return self._role_edit.text().strip()

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _validate_and_accept(self) -> None:
        if not self.name:
            QMessageBox.warning(self, "Validation Error", "Name is required.")
            self._name_edit.setFocus()
            return
        self.accept()
