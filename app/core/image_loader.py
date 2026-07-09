"""
Image loading helpers that apply EXIF orientation and optional manual rotation.

All callers should go through this module so display, detection, embeddings,
and saved annotation output use identical pixel orientation.
"""
from __future__ import annotations

from typing import Tuple

import numpy as np
from PIL import Image, ImageOps


def _normalise_quarter_turns(quarter_turns: int) -> int:
    return int(quarter_turns) % 4


def _rotate_pil_clockwise(img: Image.Image, quarter_turns: int) -> Image.Image:
    turns = _normalise_quarter_turns(quarter_turns)
    if turns == 0:
        return img
    if turns == 1:
        return img.transpose(Image.Transpose.ROTATE_270)  # 90 deg clockwise
    if turns == 2:
        return img.transpose(Image.Transpose.ROTATE_180)
    return img.transpose(Image.Transpose.ROTATE_90)  # 270 deg clockwise


def load_rgb_image(path: str, quarter_turns: int = 0) -> np.ndarray:
    """Load image as RGB uint8 after EXIF transpose and manual rotation."""
    with Image.open(path) as img:
        img = ImageOps.exif_transpose(img)
        img = img.convert("RGB")
        img = _rotate_pil_clockwise(img, quarter_turns)
        return np.array(img, dtype=np.uint8)


def load_bgr_image(path: str, quarter_turns: int = 0) -> np.ndarray:
    """Load image as BGR uint8 for OpenCV/InsightFace."""
    rgb = load_rgb_image(path, quarter_turns=quarter_turns)
    return rgb[:, :, ::-1].copy()


def get_image_size(path: str, quarter_turns: int = 0) -> Tuple[int, int]:
    """Return (width, height) after EXIF transpose and manual rotation."""
    rgb = load_rgb_image(path, quarter_turns=quarter_turns)
    h, w = rgb.shape[:2]
    return w, h


def load_qpixmap(path: str, quarter_turns: int = 0):
    """Load a QPixmap with EXIF orientation and manual rotation applied."""
    from PyQt6.QtGui import QImage, QPixmap

    rgb = load_rgb_image(path, quarter_turns=quarter_turns)
    h, w, _ = rgb.shape
    bytes_per_line = 3 * w
    qimg = QImage(
        rgb.data,
        w,
        h,
        bytes_per_line,
        QImage.Format.Format_RGB888,
    ).copy()  # detach from numpy buffer
    return QPixmap.fromImage(qimg)
