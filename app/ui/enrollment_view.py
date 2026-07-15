"""
Enrollment tab — load the master photo, draw bounding boxes, and manage
the list of enrolled people.
"""
from __future__ import annotations

import os
import uuid

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.data.annotation_store import load_annotations, save_annotations
from app.ui.widgets.annotation_form import AnnotationForm
from app.ui.widgets.photo_canvas import PhotoCanvas
from app.ui.worker import Worker


class EnrollmentView(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._current_photo: str | None = None
        self._rotation_qturns: int = 0
        self._worker: Worker | None = None
        self._last_dir: str | None = None
        self._setup_ui()
        self._load_existing()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _setup_ui(self) -> None:
        root = QHBoxLayout(self)

        # ── Left: canvas + buttons ──────────────────────────────────────
        left = QVBoxLayout()

        self.canvas = PhotoCanvas(mode="draw")
        self.canvas.bbox_drawn.connect(self._on_bbox_drawn)
        left.addWidget(self.canvas, stretch=1)

        btn_row = QHBoxLayout()
        self._load_btn = QPushButton("Load Master Photo…")
        self._load_btn.clicked.connect(self._load_photo)
        self._rotate_btn = QPushButton("Rotate 90°")
        self._rotate_btn.clicked.connect(self._rotate_photo)
        self._rotate_btn.setEnabled(False)
        self._auto_btn = QPushButton("Auto-detect Faces")
        self._auto_btn.clicked.connect(self._autodetect)
        self._auto_btn.setEnabled(False)
        btn_row.addWidget(self._load_btn)
        btn_row.addWidget(self._rotate_btn)
        btn_row.addWidget(self._auto_btn)
        left.addLayout(btn_row)

        # ── Right: people list ──────────────────────────────────────────
        right = QVBoxLayout()
        right.addWidget(QLabel("Enrolled People"))

        self._list = QListWidget()
        self._list.itemDoubleClicked.connect(self._edit_item)
        right.addWidget(self._list, stretch=1)

        edit_btn = QPushButton("Edit Selected")
        edit_btn.clicked.connect(self._edit_selected)
        del_btn = QPushButton("Delete Selected")
        del_btn.clicked.connect(self._delete_selected)
        right.addWidget(edit_btn)
        right.addWidget(del_btn)

        right_widget = QWidget()
        right_widget.setLayout(right)
        right_widget.setFixedWidth(220)

        root.addLayout(left, stretch=1)
        root.addWidget(right_widget)

    # ------------------------------------------------------------------
    # Load photo
    # ------------------------------------------------------------------

    def _load_photo(self) -> None:
        from pathlib import Path
        default_dir = self._last_dir or str(Path(__file__).parent.parent.parent / "photos")
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Master Photo", default_dir,
            "Images (*.jpg *.jpeg *.png *.tif *.tiff)"
        )
        if not path:
            return
        self._last_dir = os.path.dirname(path)
        data = load_annotations()
        data["master_photo"] = path
        data["master_photo_rotation"] = 0
        save_annotations(data)
        self._current_photo = path
        self._rotation_qturns = 0
        self.canvas.load_image(path, quarter_turns=self._rotation_qturns)
        self._rotate_btn.setEnabled(True)
        self._auto_btn.setEnabled(True)
        self._refresh()

    def _load_existing(self) -> None:
        data = load_annotations()
        master = data.get("master_photo")
        if master and os.path.exists(master):
            self._current_photo = master
            self._rotation_qturns = int(data.get("master_photo_rotation", 0)) % 4
            self.canvas.load_image(master, quarter_turns=self._rotation_qturns)
            self._rotate_btn.setEnabled(True)
            self._auto_btn.setEnabled(True)
        self._refresh()

    def _rotate_photo(self) -> None:
        if not self._current_photo:
            return
        self._rotation_qturns = (self._rotation_qturns + 1) % 4
        self.canvas.load_image(self._current_photo, quarter_turns=self._rotation_qturns)

        data = load_annotations()
        data["master_photo_rotation"] = self._rotation_qturns
        save_annotations(data)
        self._refresh()

    # ------------------------------------------------------------------
    # Refresh list + canvas overlays
    # ------------------------------------------------------------------

    def _refresh(self) -> None:
        self.canvas.clear_annotations()
        self._list.clear()
        data = load_annotations()
        for person in data.get("people", []):
            self._add_to_canvas(person)
            item = QListWidgetItem(self._label(person))
            item.setData(Qt.ItemDataRole.UserRole, person["id"])
            self._list.addItem(item)

    @staticmethod
    def _label(person: dict) -> str:
        label = person["name"]
        if person.get("role"):
            label += f"  —  {person['role']}"
        return label

    def _add_to_canvas(self, person: dict) -> None:
        bbox = tuple(person["bbox"])
        self.canvas.add_annotation(
            person["id"], bbox, self._label(person),
            colour=QColor(255, 165, 0),
        )

    # ------------------------------------------------------------------
    # Drawing a new bbox
    # ------------------------------------------------------------------

    def _on_bbox_drawn(self, bbox: tuple) -> None:
        if not self._current_photo:
            return
        self._prompt_and_save(bbox)

    def _prompt_and_save(self, bbox: tuple, existing_id: str | None = None) -> None:
        data = load_annotations()
        existing = next((p for p in data["people"] if p["id"] == existing_id), None) if existing_id else None

        form = AnnotationForm(
            self,
            name=existing["name"] if existing else "",
            role=existing.get("role", "") if existing else "",
        )
        if form.exec() != QDialog.DialogCode.Accepted:
            return

        # Extract embedding in a worker thread
        self._set_controls_enabled(False)
        from app.core.face_embedder import get_embedding_from_crop
        self._worker = Worker(
            get_embedding_from_crop,
            self._current_photo,
            bbox,
            self._rotation_qturns,
        )
        self._worker.finished.connect(
            lambda emb: self._save_person(bbox, form.name, form.role, emb, existing_id)
        )
        self._worker.error.connect(
            lambda msg: (self._set_controls_enabled(True), QMessageBox.critical(self, "Error", msg))
        )
        self._worker.start()

    def _save_person(
        self,
        bbox: tuple,
        name: str,
        role: str,
        embedding,
        existing_id: str | None,
    ) -> None:
        self._set_controls_enabled(True)
        if embedding is None:
            QMessageBox.warning(
                self, "Embedding Warning",
                f"No face embedding could be extracted for '{name}'.\n"
                "The annotation is saved, but recognition may not work.\n"
                "Try drawing the bounding box more tightly around the face."
            )

        data = load_annotations()
        if existing_id:
            for p in data["people"]:
                if p["id"] == existing_id:
                    p.update({"name": name, "role": role, "bbox": list(bbox), "embedding": embedding})
                    break
        else:
            data["people"].append({
                "id": str(uuid.uuid4()),
                "name": name,
                "role": role,
                "bbox": list(bbox),
                "embedding": embedding,
            })
        save_annotations(data)
        self._refresh()

    # ------------------------------------------------------------------
    # Auto-detect
    # ------------------------------------------------------------------

    def _autodetect(self) -> None:
        if not self._current_photo:
            return
        self._set_controls_enabled(False)
        from app.core.face_detector import detect_faces
        self._worker = Worker(detect_faces, self._current_photo, self._rotation_qturns)
        self._worker.finished.connect(self._on_autodetect_done)
        self._worker.error.connect(
            lambda msg: (self._set_controls_enabled(True), QMessageBox.critical(self, "Error", msg))
        )
        self._worker.start()

    def _on_autodetect_done(self, bboxes: list) -> None:
        self._set_controls_enabled(True)
        if not bboxes:
            QMessageBox.information(self, "Auto-detect", "No faces were detected.")
            return

        # Walk through each detected face one at a time
        for bbox in bboxes:
            self.canvas.highlight_bbox(bbox)
            QApplication.processEvents()
            form = AnnotationForm(self)
            form.setWindowTitle("Annotate detected face")
            if form.exec() != QDialog.DialogCode.Accepted:
                continue

            from app.core.face_embedder import get_embedding_from_crop
            embedding = get_embedding_from_crop(
                self._current_photo,
                bbox,
                self._rotation_qturns,
            )
            if embedding is None:
                QMessageBox.warning(
                    self, "Embedding Warning",
                    f"Could not extract embedding for '{form.name}'."
                )

            data = load_annotations()
            data["people"].append({
                "id": str(uuid.uuid4()),
                "name": form.name,
                "role": form.role,
                "bbox": list(bbox),
                "embedding": embedding,
            })
            save_annotations(data)
            self._refresh()

        self.canvas.clear_highlight()

    # ------------------------------------------------------------------
    # Edit / delete
    # ------------------------------------------------------------------

    def _edit_item(self, item: QListWidgetItem) -> None:
        person_id = item.data(Qt.ItemDataRole.UserRole)
        self._edit_person(person_id)

    def _edit_selected(self) -> None:
        items = self._list.selectedItems()
        if items:
            self._edit_item(items[0])

    def _edit_person(self, person_id: str) -> None:
        data = load_annotations()
        person = next((p for p in data["people"] if p["id"] == person_id), None)
        if not person:
            return
        form = AnnotationForm(self, name=person["name"], role=person.get("role", ""))
        if form.exec() != QDialog.DialogCode.Accepted:
            return
        person["name"] = form.name
        person["role"] = form.role
        save_annotations(data)
        self._refresh()

    def _delete_selected(self) -> None:
        items = self._list.selectedItems()
        if not items:
            return
        person_id = items[0].data(Qt.ItemDataRole.UserRole)
        reply = QMessageBox.question(
            self, "Delete Annotation",
            "Delete this person from the enrolled set?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        data = load_annotations()
        data["people"] = [p for p in data["people"] if p["id"] != person_id]
        save_annotations(data)
        self._refresh()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _set_controls_enabled(self, enabled: bool) -> None:
        self._load_btn.setEnabled(enabled)
        self._rotate_btn.setEnabled(enabled and self._current_photo is not None)
        self._auto_btn.setEnabled(enabled and self._current_photo is not None)
