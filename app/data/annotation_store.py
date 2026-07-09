"""
Load/save face annotations (enrolled people) from/to data/annotations.json.
Also provides the versioned output-path helper for annotated photos,
and helpers for persisting/restoring recognition results.
"""
from __future__ import annotations

import json
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent.parent / "data"
ANNOTATIONS_FILE = DATA_DIR / "annotations.json"
OUTPUT_DIR = Path(__file__).parent.parent.parent / "photos" / "output"


def load_annotations() -> dict:
    if not ANNOTATIONS_FILE.exists():
        return {"master_photo": None, "people": []}
    with open(ANNOTATIONS_FILE, "r", encoding="utf-8") as fh:
        return json.load(fh)


def save_annotations(data: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(ANNOTATIONS_FILE, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)


def get_output_path(input_path: str) -> str:
    """
    Return a versioned output path inside photos/output/.
    e.g.  /photos/team.jpg  →  {project}/photos/output/team-ann-01.jpg
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    p = Path(input_path)
    stem = p.stem
    ext = p.suffix
    version = 1
    while True:
        candidate = OUTPUT_DIR / f"{stem}-ann-{version:02d}{ext}"
        if not candidate.exists():
            return str(candidate)
        version += 1


# ------------------------------------------------------------------
# Recognition results persistence
# ------------------------------------------------------------------

def _results_path(input_path: str) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    p = Path(input_path)
    return OUTPUT_DIR / f"{p.stem}-results.json"


def save_recognition_results(
    input_path: str,
    results: list,
    rotation_quarter_turns: int = 0,
) -> None:
    """Save detection/recognition results alongside the source photo."""
    path = _results_path(input_path)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "source_photo": input_path,
                "rotation_quarter_turns": int(rotation_quarter_turns) % 4,
                "results": results,
            },
            fh,
            indent=2,
            ensure_ascii=False,
        )


def load_recognition_payload(input_path: str) -> dict | None:
    """Load saved recognition payload, including any persisted rotation."""
    path = _results_path(input_path)
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)

    # Backward compatibility with older sidecars that only contained results.
    if "results" not in data and isinstance(data, list):
        data = {"results": data}
    data["rotation_quarter_turns"] = int(data.get("rotation_quarter_turns", 0)) % 4
    data["results"] = data.get("results", [])

    # Re-apply current name_en values from annotations (translations may have changed)
    ann_data = load_annotations()
    name_to_en = {p["name"]: p.get("name_en", "") for p in ann_data.get("people", [])}
    for r in data["results"]:
        hebrew = r.get("name", "")
        if hebrew in name_to_en:
            r["name_en"] = name_to_en[hebrew]

    return data


def load_recognition_results(input_path: str) -> list | None:
    """
    Load previously saved results for input_path.
    Also refreshes name_en from the current annotations so that updated
    translations are picked up without re-running face detection.
    Returns None if no saved results exist.
    """
    payload = load_recognition_payload(input_path)
    if payload is None:
        return None
    return payload.get("results", [])

