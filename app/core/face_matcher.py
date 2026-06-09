"""
Match face embeddings against the enrolled set using cosine similarity.
"""
from __future__ import annotations

import numpy as np
from typing import Optional, List


def cosine_similarity(emb1: List[float], emb2: List[float]) -> float:
    v1 = np.asarray(emb1, dtype=np.float32)
    v2 = np.asarray(emb2, dtype=np.float32)
    n1, n2 = np.linalg.norm(v1), np.linalg.norm(v2)
    if n1 == 0 or n2 == 0:
        return 0.0
    return float(np.dot(v1 / n1, v2 / n2))


def match_all_faces(face_list: List[dict], threshold: float = 0.45) -> List[dict]:
    """
    Match a list of detected faces against all enrolled people.

    face_list items: {"bbox": (x1,y1,x2,y2), "embedding": list|None, "det_score": float}

    Returns list of:
        {"bbox": ..., "name": str, "role": str, "confidence": float}
    """
    from app.data.annotation_store import load_annotations
    from app.data.settings import load_settings

    data = load_annotations()
    people = data.get("people", [])
    settings = load_settings()
    unknown_label = settings.get("unknown_label", "Unknown")

    results = []
    for face in face_list:
        bbox = face["bbox"]
        query = face.get("embedding")

        if query is None or not people:
            results.append({"bbox": bbox, "name": unknown_label, "role": "", "confidence": 0.0})
            continue

        best_person, best_score = None, -1.0
        for person in people:
            stored = person.get("embedding")
            if not stored:
                continue
            score = cosine_similarity(query, stored)
            if score > best_score:
                best_score = score
                best_person = person

        if best_person is None or best_score < threshold:
            results.append({"bbox": bbox, "name": unknown_label, "name_en": "", "role": "", "confidence": round(best_score * 100, 1), "_embedding": query})
        else:
            results.append({
                "bbox": bbox,
                "name": best_person.get("name", unknown_label),
                "name_en": best_person.get("name_en", ""),
                "role": best_person.get("role", ""),
                "confidence": round(best_score * 100, 1),
                "_embedding": query,
            })

    return results
