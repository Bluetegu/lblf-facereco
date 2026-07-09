"""
Extract a normalised 512-d face embedding from a manually drawn bounding box.
Used during enrollment when the user draws the bbox themselves.

Strategy
--------
1. Run InsightFace detection on the FULL image (better accuracy, proper alignment).
2. Pick the detected face whose centre falls inside the user's drawn bbox.
   If multiple faces qualify, pick the one with the highest detection score.
3. If no detected face centre falls inside the bbox, widen the search to the
   nearest face (useful when the drawn box is slightly off).
4. Last resort: feed the raw crop directly to the recognition model.
"""
from __future__ import annotations

import cv2
import numpy as np
from typing import Optional, List

from app.core.image_loader import load_bgr_image


def get_embedding_from_crop(
    image_path: str,
    bbox: tuple,
    quarter_turns: int = 0,
) -> Optional[List[float]]:
    """
    Extract a normalised 512-d embedding for the face inside bbox.

    bbox: (x1, y1, x2, y2) in image pixel coordinates.
    Returns None if no embedding could be extracted.
    """
    from app.core.face_detector import _get_analyzer

    img = load_bgr_image(image_path, quarter_turns=quarter_turns)
    if img is None:
        return None

    x1, y1, x2, y2 = [int(v) for v in bbox]
    cx = (x1 + x2) / 2.0
    cy = (y1 + y2) / 2.0

    analyzer = _get_analyzer()
    faces = analyzer.get(img)

    if faces:
        # --- Strategy 1: face centre is inside the drawn bbox ---
        candidates = []
        for face in faces:
            fx1, fy1, fx2, fy2 = face.bbox
            fcx = (fx1 + fx2) / 2.0
            fcy = (fy1 + fy2) / 2.0
            if x1 <= fcx <= x2 and y1 <= fcy <= y2:
                candidates.append(face)

        if candidates:
            best = max(candidates, key=lambda f: f.det_score)
            if best.normed_embedding is not None:
                return best.normed_embedding.tolist()

        # --- Strategy 2: nearest face centre (drawn box may be slightly off) ---
        def dist(face):
            fx1, fy1, fx2, fy2 = face.bbox
            return ((((fx1 + fx2) / 2) - cx) ** 2 + (((fy1 + fy2) / 2) - cy) ** 2) ** 0.5

        nearest = min(faces, key=dist)
        tolerance = max(x2 - x1, y2 - y1) * 0.75
        if dist(nearest) < tolerance and nearest.normed_embedding is not None:
            return nearest.normed_embedding.tolist()

    # --- Strategy 3: feed crop directly to the recognition model ---
    return _embed_crop_directly(img, (x1, y1, x2, y2), analyzer)


def _embed_crop_directly(
    img: np.ndarray, bbox: tuple, analyzer
) -> Optional[List[float]]:
    """Feed a padded crop straight into the recognition model without detection."""
    x1, y1, x2, y2 = bbox
    h, w = img.shape[:2]
    pad = max(int((x2 - x1) * 0.2), 10)
    crop = img[max(0, y1 - pad): min(h, y2 + pad),
               max(0, x1 - pad): min(w, x2 + pad)]
    if crop.size == 0:
        return None

    try:
        # Resize to the 112×112 input the ArcFace model expects
        face_img = cv2.resize(crop, (112, 112))
        face_img = cv2.cvtColor(face_img, cv2.COLOR_BGR2RGB)
        face_img = np.transpose(face_img, (2, 0, 1)).astype(np.float32)
        face_img = (face_img - 127.5) / 127.5
        face_img = np.expand_dims(face_img, axis=0)

        # Locate the recognition model inside the analyzer
        rec = None
        if hasattr(analyzer, "models"):
            models = analyzer.models
            if isinstance(models, dict):
                rec = models.get("recognition")
            else:
                for m in models:
                    if hasattr(m, "taskname") and m.taskname == "recognition":
                        rec = m
                        break

        if rec is None:
            return None

        embedding = rec.get_feat(face_img).flatten()
        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding = embedding / norm
        return embedding.tolist()
    except Exception:
        return None

