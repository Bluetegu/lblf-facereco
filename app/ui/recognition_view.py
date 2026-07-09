"""
Recognition tab — load a photo, detect and identify faces, display results,
generate a blog caption, and save the annotated output.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.core.image_loader import get_image_size
from app.data.annotation_store import (
    get_output_path,
    load_annotations,
    load_recognition_payload,
    load_recognition_results,
    save_recognition_results,
)
from app.data.settings import load_settings
from app.ui.widgets.assign_name_dialog import AssignNameDialog
from app.ui.widgets.photo_canvas import PhotoCanvas
from app.ui.worker import Worker


class RecognitionView(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._current_photo: str | None = None
        self._rotation_qturns: int = 0
        self._threshold: float = float(load_settings().get("confidence_threshold", 0.45))
        self._results: list[dict] = []
        self._captions: dict[str, str] = {"en": "", "he": ""}
        self._worker: Worker | None = None
        self._setup_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _setup_ui(self) -> None:
        root = QHBoxLayout(self)

        # ── Left: canvas + buttons ──────────────────────────────────────
        left = QVBoxLayout()

        self._filename_label = QLabel("No photo loaded")
        self._filename_label.setStyleSheet("font-weight: bold; padding: 2px 4px;")
        left.addWidget(self._filename_label)

        self.canvas = PhotoCanvas(mode="view")
        left.addWidget(self.canvas, stretch=1)

        btn_row = QHBoxLayout()
        self._load_btn = QPushButton("Load Photo…")
        self._load_btn.clicked.connect(self._load_photo)
        self._rotate_btn = QPushButton("Rotate 90°")
        self._rotate_btn.clicked.connect(self._rotate_photo)
        self._rotate_btn.setEnabled(False)
        self._detect_btn = QPushButton("Detect & Recognise")
        self._detect_btn.clicked.connect(self._detect_and_recognise)
        self._detect_btn.setEnabled(False)
        self._reload_btn = QPushButton("Refresh Caption")
        self._reload_btn.clicked.connect(self._load_previous_results)
        self._reload_btn.setEnabled(False)
        self._reload_btn.setToolTip("Reload saved results with current translations and regenerate caption")
        btn_row.addWidget(self._load_btn)
        btn_row.addWidget(self._rotate_btn)
        btn_row.addWidget(self._detect_btn)
        btn_row.addWidget(self._reload_btn)
        left.addLayout(btn_row)

        # ── Right: results list + description + save ────────────────────
        right = QVBoxLayout()

        right.addWidget(QLabel("Recognised People"))

        threshold_row = QHBoxLayout()
        threshold_row.addWidget(QLabel("Threshold"))
        self._threshold_spin = QDoubleSpinBox()
        self._threshold_spin.setDecimals(2)
        self._threshold_spin.setRange(0.00, 1.00)
        self._threshold_spin.setSingleStep(0.01)
        self._threshold_spin.setValue(self._threshold)
        self._threshold_spin.setToolTip(
            "Lower threshold to reveal weaker candidate matches; raise it to be stricter."
        )
        self._threshold_spin.valueChanged.connect(self._on_threshold_changed)
        threshold_row.addWidget(self._threshold_spin)

        self._threshold_reset_btn = QPushButton("Reset")
        self._threshold_reset_btn.setToolTip("Reset threshold to the default value from settings")
        self._threshold_reset_btn.clicked.connect(self._reset_threshold)
        threshold_row.addWidget(self._threshold_reset_btn)
        right.addLayout(threshold_row)

        self._results_list = QListWidget()
        self._results_list.itemDoubleClicked.connect(self._override_result)
        right.addWidget(self._results_list, stretch=1)

        right.addWidget(QLabel("Blog Caption"))

        caption_toggle_row = QHBoxLayout()
        caption_toggle_row.setSpacing(8)
        self._caption_lang_group = QButtonGroup(self)
        self._caption_lang_group.setExclusive(True)

        self._caption_lang_en_btn = QPushButton("English")
        self._caption_lang_en_btn.setCheckable(True)
        self._caption_lang_en_btn.setChecked(True)
        self._caption_lang_he_btn = QPushButton("Hebrew")
        self._caption_lang_he_btn.setCheckable(True)

        lang_toggle_style = (
            "QPushButton {"
            " padding: 6px 12px;"
            " border: 1px solid #8FA1B3;"
            " border-radius: 6px;"
            " background: #F2F5F8;"
            " color: #22313F;"
            " font-weight: 600;"
            " min-height: 26px;"
            "}"
            "QPushButton:checked {"
            " background: #0A7A4A;"
            " color: white;"
            " border-color: #08633C;"
            "}"
            "QPushButton:hover:!checked {"
            " background: #E4EBF2;"
            "}"
        )
        self._caption_lang_en_btn.setStyleSheet(lang_toggle_style)
        self._caption_lang_he_btn.setStyleSheet(lang_toggle_style)

        self._caption_lang_group.addButton(self._caption_lang_en_btn)
        self._caption_lang_group.addButton(self._caption_lang_he_btn)
        self._caption_lang_group.buttonClicked.connect(self._on_caption_language_changed)

        caption_toggle_row.addWidget(self._caption_lang_en_btn)
        caption_toggle_row.addWidget(self._caption_lang_he_btn)
        caption_toggle_row.addStretch(1)
        right.addLayout(caption_toggle_row)

        self._description = QTextEdit()
        self._description.setPlaceholderText(
            "Run recognition to generate a blog-post caption…"
        )
        self._description.setReadOnly(True)
        right.addWidget(self._description, stretch=1)

        self._save_btn = QPushButton("Save Annotated Photo")
        self._save_btn.clicked.connect(self._save_annotated)
        self._save_btn.setEnabled(False)
        right.addWidget(self._save_btn)

        right_widget = QWidget()
        right_widget.setLayout(right)
        right_widget.setFixedWidth(260)

        root.addLayout(left, stretch=1)
        root.addWidget(right_widget)

    # ------------------------------------------------------------------
    # Load photo
    # ------------------------------------------------------------------

    def _load_photo(self) -> None:
        from pathlib import Path
        default_dir = str(Path(__file__).parent.parent.parent / "photos")
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Photo", default_dir,
            "Images (*.jpg *.jpeg *.png *.tif *.tiff)"
        )
        if not path:
            return
        settings = load_settings()
        self._current_photo = path
        self._rotation_qturns = 0
        self._threshold = float(settings.get("confidence_threshold", 0.45))
        self._threshold_spin.blockSignals(True)
        self._threshold_spin.setValue(self._threshold)
        self._threshold_spin.blockSignals(False)
        self._results = []
        self._captions = {"en": "", "he": ""}
        payload = load_recognition_payload(path)
        if payload is not None:
            self._rotation_qturns = payload.get("rotation_quarter_turns", 0)
        self.canvas.load_image(path, quarter_turns=self._rotation_qturns)
        self.canvas.clear_annotations()
        self._results_list.clear()
        self._description.clear()
        self._rotate_btn.setEnabled(True)
        self._detect_btn.setEnabled(True)
        self._save_btn.setEnabled(False)
        self._filename_label.setText(Path(path).name)
        self._reload_btn.setEnabled(payload is not None)

    def _rotate_photo(self) -> None:
        if not self._current_photo:
            return
        if self._results:
            reply = QMessageBox.question(
                self,
                "Rotate Photo",
                "Rotating clears current on-screen recognition results. Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        self._rotation_qturns = (self._rotation_qturns + 1) % 4
        self.canvas.load_image(self._current_photo, quarter_turns=self._rotation_qturns)
        self.canvas.clear_annotations()
        self._results = []
        self._results_list.clear()
        self._description.clear()
        self._save_btn.setEnabled(False)

    # ------------------------------------------------------------------
    # Detection + recognition
    # ------------------------------------------------------------------

    def _detect_and_recognise(self) -> None:
        if not self._current_photo:
            return
        data = load_annotations()
        if not data.get("people"):
            QMessageBox.warning(
                self, "No Enrolled People",
                "Please enrol people in the master photo first\n"
                "(use the 'Enrol Master Photo' tab)."
            )
            return

        self._set_controls_enabled(False)
        from app.core.face_detector import detect_faces_with_embeddings
        self._worker = Worker(
            detect_faces_with_embeddings,
            self._current_photo,
            self._rotation_qturns,
        )
        self._worker.finished.connect(self._on_faces_detected)
        self._worker.error.connect(
            lambda msg: (self._set_controls_enabled(True), QMessageBox.critical(self, "Error", msg))
        )
        self._worker.start()

    def _on_faces_detected(self, face_list: list) -> None:
        if not face_list:
            self._set_controls_enabled(True)
            QMessageBox.information(self, "No Faces", "No faces were detected in this photo.")
            return

        threshold = float(self._threshold_spin.value())

        from app.core.face_matcher import match_all_faces
        self._results = match_all_faces(face_list, threshold=threshold)
        # Persist results so translations can be regenerated later
        save_recognition_results(
            self._current_photo,
            self._results,
            rotation_quarter_turns=self._rotation_qturns,
        )
        self._reload_btn.setEnabled(True)
        self._set_controls_enabled(True)
        self._display_results()

    def _on_threshold_changed(self, value: float) -> None:
        self._threshold = float(value)
        if not self._results:
            return
        self._rematch_results(self._threshold)
        self._display_results()
        if self._current_photo:
            save_recognition_results(
                self._current_photo,
                self._results,
                rotation_quarter_turns=self._rotation_qturns,
            )

    def _reset_threshold(self) -> None:
        default_threshold = float(load_settings().get("confidence_threshold", 0.45))
        self._threshold_spin.setValue(default_threshold)

    def _rematch_results(self, threshold: float) -> None:
        from app.core.face_matcher import match_all_faces

        idx_map: list[int] = []
        face_list: list[dict] = []
        for idx, result in enumerate(self._results):
            if result.get("_manual_override"):
                continue
            face_list.append({
                "bbox": result.get("bbox"),
                "embedding": result.get("_embedding"),
                "det_score": 1.0,
            })
            idx_map.append(idx)

        if not face_list:
            return

        rematched = match_all_faces(face_list, threshold=threshold)
        for idx, fresh in zip(idx_map, rematched):
            self._results[idx].update({
                "bbox": fresh.get("bbox", self._results[idx].get("bbox")),
                "name": fresh.get("name", self._results[idx].get("name", "")),
                "name_en": fresh.get("name_en", self._results[idx].get("name_en", "")),
                "role": fresh.get("role", self._results[idx].get("role", "")),
                "confidence": fresh.get("confidence", self._results[idx].get("confidence")),
                "_embedding": fresh.get("_embedding", self._results[idx].get("_embedding")),
            })

    def _display_results(self) -> None:
        self.canvas.clear_annotations()
        self._results_list.clear()

        settings = load_settings()
        unknown_label = settings.get("unknown_label", "Unknown")
        known_colour = QColor(settings.get("annotate_colour", "#00C850"))

        for idx, result in enumerate(self._results):
            ann_id = str(idx)
            name = result["name"]
            role = result.get("role", "")
            confidence = result.get("confidence")
            is_known = name != unknown_label

            label = name
            if role:
                label += f" ({role})"
            colour = known_colour if is_known else QColor(220, 80, 80)
            self.canvas.add_annotation(ann_id, result["bbox"], label, colour)

            # Always show confidence in the sidebar
            if confidence == "N/A":
                conf_str = "N/A"
            elif confidence is not None:
                conf_str = f"{confidence:.1f}%"
            else:
                conf_str = "N/A"
            list_label = f"{label}  [{conf_str}]"
            item = QListWidgetItem(list_label)
            item.setData(Qt.ItemDataRole.UserRole, idx)
            self._results_list.addItem(item)

        # Generate caption
        try:
            img_width, _ = get_image_size(
                self._current_photo,
                quarter_turns=self._rotation_qturns,
            )
        except Exception:
            img_width = 1000

        from app.core.description_gen import generate_descriptions
        self._captions = generate_descriptions(self._results, img_width=img_width)
        self._on_caption_language_changed()
        self._save_btn.setEnabled(True)

    def _on_caption_language_changed(self, _button=None) -> None:
        lang = "he" if self._caption_lang_he_btn.isChecked() else "en"
        self._description.setPlainText(self._captions.get(lang, ""))

    # ------------------------------------------------------------------
    # Load previous results (for regenerating with updated translations)
    # ------------------------------------------------------------------

    def _load_previous_results(self) -> None:
        if not self._current_photo:
            return
        payload = load_recognition_payload(self._current_photo)
        if payload is None:
            QMessageBox.information(self, "No Saved Results",
                                    "No saved results found for this photo.")
            return
        self._rotation_qturns = payload.get("rotation_quarter_turns", 0)
        self.canvas.load_image(self._current_photo, quarter_turns=self._rotation_qturns)
        self._results = payload.get("results", [])
        self._display_results()

    # ------------------------------------------------------------------
    # Manual override
    # ------------------------------------------------------------------

    def _override_result(self, item: QListWidgetItem) -> None:
        idx = item.data(Qt.ItemDataRole.UserRole)
        result = self._results[idx]

        # Highlight this face on the canvas so the user knows which one is being edited
        self.canvas.highlight_bbox(result["bbox"])

        enrolled = load_annotations().get("people", [])
        dlg = AssignNameDialog(
            self,
            current_name=result["name"],
            enrolled_people=enrolled,
        )
        dlg.setWindowTitle("Assign / Correct Person")
        accepted = dlg.exec() == QDialog.DialogCode.Accepted
        self.canvas.clear_highlight()

        if not accepted:
            return

        if dlg.mark_unknown:
            from app.data.settings import load_settings
            unknown_label = load_settings().get("unknown_label", "Unknown")
            result["name"] = unknown_label
            result["role"] = ""
            result["name_en"] = ""
            result["confidence"] = "N/A"
            result["_manual_override"] = True
            if self._current_photo:
                save_recognition_results(
                    self._current_photo,
                    self._results,
                    rotation_quarter_turns=self._rotation_qturns,
                )
            self._display_results()
            return

        if not dlg.name:
            return

        result["name"] = dlg.name
        # Role always comes from the enrollment profile; new names get no role
        result["role"] = dlg.role
        result["name_en"] = dlg.name_en
        result["_manual_override"] = True

        # Recalculate confidence against the newly assigned person's embedding
        if dlg.is_enrolled:
            query_emb = result.get("_embedding")
            enrolled = load_annotations().get("people", [])
            person = next((p for p in enrolled if p["name"] == dlg.name), None)
            if query_emb and person and person.get("embedding"):
                from app.core.face_matcher import cosine_similarity
                score = cosine_similarity(query_emb, person["embedding"])
                result["confidence"] = round(score * 100, 1)
            else:
                result["confidence"] = 0.0
        else:
            result["confidence"] = "N/A"

        # Persist the corrected state so Refresh Translations won't revert it
        if self._current_photo:
            save_recognition_results(
                self._current_photo,
                self._results,
                rotation_quarter_turns=self._rotation_qturns,
            )

        self._display_results()

    # ------------------------------------------------------------------
    # Save annotated photo
    # ------------------------------------------------------------------

    def _save_annotated(self) -> None:
        if not self._current_photo or not self._results:
            return
        output_path = get_output_path(self._current_photo)

        from app.core.photo_annotator import annotate_and_save
        try:
            annotate_and_save(
                self._current_photo,
                self._results,
                output_path,
                rotation_quarter_turns=self._rotation_qturns,
            )
        except Exception as exc:
            QMessageBox.critical(self, "Save Error", str(exc))
            return

        QMessageBox.information(
            self, "Saved",
            f"Annotated photo saved to:\n{output_path}"
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _set_controls_enabled(self, enabled: bool) -> None:
        self._load_btn.setEnabled(enabled)
        self._rotate_btn.setEnabled(enabled and self._current_photo is not None)
        self._detect_btn.setEnabled(enabled)
        self._threshold_spin.setEnabled(enabled and self._current_photo is not None)
        self._threshold_reset_btn.setEnabled(enabled and self._current_photo is not None)
        self._reload_btn.setEnabled(enabled and self._current_photo is not None and
                                     load_recognition_results(self._current_photo) is not None
                                     if enabled else False)
        self._save_btn.setEnabled(enabled and bool(self._results))
