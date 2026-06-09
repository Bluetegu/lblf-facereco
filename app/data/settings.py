"""
Load application settings from settings.json in the project root.
"""
from __future__ import annotations

import json
from pathlib import Path

_SETTINGS_FILE = Path(__file__).parent.parent.parent / "settings.json"

_DEFAULTS: dict = {
    "confidence_threshold": 0.45,
    "insightface_model": "buffalo_l",
    "unknown_label": "Unknown",
    "annotate_role": False,
    "annotate_language": "he",
    "annotate_colour": "#00C850",
    "caption_include_role": False,
}


def load_settings() -> dict:
    if _SETTINGS_FILE.exists():
        with open(_SETTINGS_FILE, "r", encoding="utf-8") as fh:
            overrides = json.load(fh)
        return {**_DEFAULTS, **overrides}
    return dict(_DEFAULTS)
