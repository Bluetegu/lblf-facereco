"""
Draw recognition overlays onto a photo using Qt's QPainter pipeline and save
the result at full original resolution.

This produces output identical to the on-screen canvas:
  - 1px coloured rectangle outline (no fill)
  - Coloured bold label above the box (no background, no filled rectangle)
  - Native Qt text rendering — handles Hebrew RTL automatically
  - arabic-reshaper / python-bidi are no longer needed for saved images

arabic-reshaper / python-bidi are kept in requirements.txt for now but are
not used here.
"""
from __future__ import annotations

from pathlib import Path
from typing import List

from app.core.image_loader import load_qpixmap


def annotate_and_save(
    input_path: str,
    results: List[dict],
    output_path: str,
    rotation_quarter_turns: int = 0,
) -> None:
    """
    Draw bounding boxes and name labels on the photo and save to output_path.

    results items: {"bbox": (x1,y1,x2,y2), "name": str, "name_en": str,
                    "role": str, "confidence": float|str}
    """
    from PyQt6.QtCore import Qt, QRectF
    from PyQt6.QtGui import QColor, QFont, QPainter, QPen

    from app.data.settings import load_settings
    settings = load_settings()
    unknown_label = settings.get("unknown_label", "Unknown")
    show_role = settings.get("annotate_role", False)
    language = settings.get("annotate_language", "he")
    box_colour = QColor(settings.get("annotate_colour", "#00C850"))

    pixmap = load_qpixmap(input_path, quarter_turns=rotation_quarter_turns)
    if pixmap.isNull():
        raise FileNotFoundError(f"Cannot load image: {input_path}")

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

    # Scale font size relative to image height so labels are readable on
    # large scans without being enormous on small images.
    font_size = max(14, int(pixmap.height() / 60))
    font = QFont("Helvetica", font_size, QFont.Weight.Bold)
    painter.setFont(font)

    pen = QPen(box_colour, max(2, int(pixmap.height() / 600)))  # thin but visible

    for result in results:
        name = result["name"]
        if name == unknown_label:
            continue

        x1, y1, x2, y2 = result["bbox"]
        role = result.get("role", "")

        # Bounding box — outline only, no fill
        painter.setPen(pen)
        painter.drawRect(int(x1), int(y1), int(x2 - x1), int(y2 - y1))

        # Determine display label
        if language == "en":
            display_name = result.get("name_en", "").strip()
            if not display_name:
                continue  # no translation — box only
        else:
            display_name = name

        label = display_name
        if show_role and role:
            label += f" ({role})"

        # Draw label above the box; Qt handles Hebrew RTL automatically
        fm = painter.fontMetrics()
        text_h = fm.height()
        label_y = int(y1) - 4
        if label_y - text_h < 0:
            label_y = int(y2) + text_h + 4

        painter.setPen(QPen(box_colour))
        painter.drawText(int(x1), label_y, label)

    painter.end()

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    pixmap.save(output_path)

