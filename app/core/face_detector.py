"""
Face detection using InsightFace (RetinaFace + ArcFace via buffalo_l model pack).
All detected faces include a 512-d normalised embedding ready for cosine matching.
"""
from __future__ import annotations

import numpy as np
from typing import List, Tuple

from app.core.image_loader import load_bgr_image

_analyzer = None


def _get_analyzer():
    global _analyzer
    if _analyzer is None:
        import onnxruntime as ort
        from insightface.app import FaceAnalysis
        from app.data.settings import load_settings

        settings = load_settings()
        model_name = settings.get("insightface_model", "buffalo_l")

        available = ort.get_available_providers()
        providers = [p for p in ["CoreMLExecutionProvider", "CPUExecutionProvider"]
                     if p in available]

        _analyzer = FaceAnalysis(name=model_name, providers=providers)
        _analyzer.prepare(ctx_id=0, det_size=(640, 640))
    return _analyzer


def _load_bgr(path: str, quarter_turns: int = 0) -> np.ndarray:
    img = load_bgr_image(path, quarter_turns=quarter_turns)
    if img is None:
        raise FileNotFoundError(f"Cannot load image: {path}")
    return img


def detect_faces(image_path: str, quarter_turns: int = 0) -> List[Tuple[int, int, int, int]]:
    """Return list of (x1, y1, x2, y2) bounding boxes for all detected faces."""
    analyzer = _get_analyzer()
    img = _load_bgr(image_path, quarter_turns=quarter_turns)
    h, w = img.shape[:2]
    faces = analyzer.get(img)
    return [
        (
            max(0, int(f.bbox[0])), max(0, int(f.bbox[1])),
            min(w, int(f.bbox[2])), min(h, int(f.bbox[3])),
        )
        for f in faces
    ]


def detect_faces_with_embeddings(image_path: str, quarter_turns: int = 0) -> List[dict]:
    """
    Detect all faces and return their bboxes and normalised 512-d embeddings.

    Returns list of:
        {"bbox": (x1, y1, x2, y2), "embedding": list[float] | None, "det_score": float}
    """
    analyzer = _get_analyzer()
    img = _load_bgr(image_path, quarter_turns=quarter_turns)
    h, w = img.shape[:2]
    faces = analyzer.get(img)
    results = []
    for f in faces:
        bbox = (
            max(0, int(f.bbox[0])), max(0, int(f.bbox[1])),
            min(w, int(f.bbox[2])), min(h, int(f.bbox[3])),
        )
        embedding = f.normed_embedding.tolist() if f.normed_embedding is not None else None
        results.append({
            "bbox": bbox,
            "embedding": embedding,
            "det_score": float(f.det_score),
        })
    return results
