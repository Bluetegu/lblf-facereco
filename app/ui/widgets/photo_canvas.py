"""
Zoomable photo canvas built on QGraphicsView.

Modes
-----
draw  — enrollment tab; user can click-drag to draw bounding boxes.
view  — recognition tab; display-only with annotation overlays.

Signals
-------
bbox_drawn(tuple)  — emitted when a new rectangle is drawn; value is (x1,y1,x2,y2)
                     in image pixel coordinates.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt, QRectF, QSizeF, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPen
from PyQt6.QtWidgets import QGraphicsScene, QGraphicsView

from app.core.image_loader import load_qpixmap


class PhotoCanvas(QGraphicsView):
    bbox_drawn = pyqtSignal(tuple)  # (x1, y1, x2, y2) in image coords

    def __init__(self, parent=None, mode: str = "draw"):
        super().__init__(parent)
        self._mode = mode

        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        self._pixmap_item = None
        self._annotation_items: dict[str, list] = {}  # id -> [rect_item, text_item]
        self._highlight_item = None

        # Drawing state
        self._drawing = False
        self._draw_start = None
        self._temp_rect_item = None
        self._min_scale: float = 0.0

        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setRenderHint(self._render_antialiasing())
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setBackgroundBrush(QColor(40, 40, 40))

    @staticmethod
    def _render_antialiasing():
        from PyQt6.QtGui import QPainter
        return QPainter.RenderHint.Antialiasing

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def load_image(self, path: str, quarter_turns: int = 0) -> None:
        self._scene.clear()
        self._annotation_items.clear()
        self._highlight_item = None
        self._temp_rect_item = None

        pixmap = load_qpixmap(path, quarter_turns=quarter_turns)
        if pixmap.isNull():
            return
        self._pixmap_item = self._scene.addPixmap(pixmap)
        self._scene.setSceneRect(QRectF(pixmap.rect()))
        self.resetTransform()
        self.fitInView(self._pixmap_item, Qt.AspectRatioMode.KeepAspectRatio)
        self._min_scale = self.transform().m11()

    def add_annotation(
        self,
        ann_id: str,
        bbox: tuple,
        label: str,
        colour: QColor | None = None,
    ) -> None:
        if colour is None:
            colour = QColor(255, 165, 0)
        x1, y1, x2, y2 = bbox
        rect = QRectF(x1, y1, x2 - x1, y2 - y1)

        pen = QPen(colour, 2)
        rect_item = self._scene.addRect(rect, pen)

        text_item = self._scene.addText(label)
        text_item.setDefaultTextColor(colour)
        text_item.setFont(QFont("Helvetica", 11, QFont.Weight.Bold))
        text_item.setPos(x1, max(0.0, y1 - 22))

        self._annotation_items[ann_id] = [rect_item, text_item]

    def remove_annotation(self, ann_id: str) -> None:
        items = self._annotation_items.pop(ann_id, None)
        if items:
            for item in items:
                self._scene.removeItem(item)

    def clear_annotations(self) -> None:
        for ann_id in list(self._annotation_items):
            self.remove_annotation(ann_id)

    def highlight_bbox(self, bbox: tuple) -> None:
        """Draw a temporary highlight (used during auto-detect enrollment)."""
        self.clear_highlight()
        x1, y1, x2, y2 = bbox
        pen = QPen(QColor(255, 255, 0), 3, Qt.PenStyle.DashLine)
        self._highlight_item = self._scene.addRect(QRectF(x1, y1, x2 - x1, y2 - y1), pen)

    def clear_highlight(self) -> None:
        if self._highlight_item:
            self._scene.removeItem(self._highlight_item)
            self._highlight_item = None

    # ------------------------------------------------------------------
    # Mouse events
    # ------------------------------------------------------------------

    def mousePressEvent(self, event) -> None:
        if self._mode == "draw" and self._pixmap_item:
            if event.button() == Qt.MouseButton.LeftButton:
                scene_pos = self.mapToScene(event.pos())
                if self._pixmap_item.boundingRect().contains(scene_pos):
                    self._drawing = True
                    self._draw_start = scene_pos
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drawing and self._draw_start:
            current = self.mapToScene(event.pos())
            rect = QRectF(self._draw_start, current).normalized()
            if self._temp_rect_item:
                self._scene.removeItem(self._temp_rect_item)
            pen = QPen(QColor(255, 255, 0), 2, Qt.PenStyle.DashLine)
            self._temp_rect_item = self._scene.addRect(rect, pen)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._drawing and event.button() == Qt.MouseButton.LeftButton:
            self._drawing = False
            current = self.mapToScene(event.pos())
            rect = QRectF(self._draw_start, current).normalized()

            if self._temp_rect_item:
                self._scene.removeItem(self._temp_rect_item)
                self._temp_rect_item = None

            if rect.width() > 10 and rect.height() > 10 and self._pixmap_item:
                clamped = rect.intersected(self._pixmap_item.boundingRect())
                if clamped.width() > 10 and clamped.height() > 10:
                    self.bbox_drawn.emit((
                        int(clamped.x()),
                        int(clamped.y()),
                        int(clamped.x() + clamped.width()),
                        int(clamped.y() + clamped.height()),
                    ))
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event) -> None:
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        if factor < 1 and self._min_scale > 0:
            new_scale = self.transform().m11() * factor
            if new_scale < self._min_scale:
                return
        self.scale(factor, factor)
