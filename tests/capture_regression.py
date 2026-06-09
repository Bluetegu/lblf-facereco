#!/usr/bin/env python3
"""
Capture a regression test fixture from a recognition sidecar file.

Usage
-----
    python tests/capture_regression.py <sidecar_json> <expected_rows> [fixture_name]

Arguments
---------
sidecar_json    Path to a *-results.json file produced by the app.
expected_rows   Integer: how many rows the caption SHOULD produce for this photo.
fixture_name    Optional slug for the output file (default: stem of the sidecar).

Examples
--------
    # master.jpg produced 5 rows; you expect 3:
    python tests/capture_regression.py photos/output/master-results.json 3

    # Give it an explicit name:
    python tests/capture_regression.py photos/output/master-results.json 3 school_photo_1956

Output
------
Writes  tests/fixtures/<fixture_name>.json
Prints the rows the algorithm currently assigns so you can verify the expected
value before committing.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Ensure project root is on the path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.core.description_gen import _cluster_into_rows


FIXTURES_DIR = Path(__file__).parent / "fixtures"


def main() -> None:
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)

    sidecar_path = Path(sys.argv[1])
    if not sidecar_path.exists():
        print(f"ERROR: file not found: {sidecar_path}", file=sys.stderr)
        sys.exit(1)

    try:
        expected_rows = int(sys.argv[2])
    except ValueError:
        print(f"ERROR: expected_rows must be an integer, got {sys.argv[2]!r}",
              file=sys.stderr)
        sys.exit(1)

    fixture_name = sys.argv[3] if len(sys.argv) >= 4 else sidecar_path.stem.replace("-results", "")

    with open(sidecar_path, encoding="utf-8") as fh:
        data = json.load(fh)

    # Sidecar format: {"source_photo": "...", "results": [...]}
    if isinstance(data, dict):
        results = data.get("results", [])
    else:
        results = data  # legacy bare-list format

    # Keep only fields the clustering algorithm needs
    faces = []
    for r in results:
        name = r.get("name", "")
        bbox = r.get("bbox")
        if not bbox:
            continue
        faces.append({
            "name": name,
            "name_en": r.get("name_en", ""),
            "role": r.get("role", ""),
            "bbox": bbox,
        })

    if not faces:
        print("ERROR: no faces with bbox found in sidecar.", file=sys.stderr)
        sys.exit(1)

    # Show what the current algorithm produces
    current_rows = _cluster_into_rows(faces)
    print(f"\nCurrent algorithm produces {len(current_rows)} row(s):")
    for i, row in enumerate(current_rows):
        names = [f["name"] for f in row]
        print(f"  Row {i + 1}: {names}")

    # Optionally capture expected row membership (names in order)
    expected_row_members: list[list[str]] | None = None
    print(f"\nExpected rows: {expected_rows}")
    answer = input(
        "\nDo you also want to lock in the expected face-to-row assignments? [y/N] "
    ).strip().lower()
    if answer == "y":
        expected_row_members = []
        for row_num in range(1, expected_rows + 1):
            raw = input(
                f"  Row {row_num} names (comma-separated, left-to-right, or blank to skip): "
            ).strip()
            if raw:
                expected_row_members.append([n.strip() for n in raw.split(",")])
            else:
                expected_row_members.append([])

    fixture = {
        "description": f"Captured from {sidecar_path.name}",
        "source_file": sidecar_path.name,
        "faces": faces,
        "expected_rows": expected_rows,
    }
    if expected_row_members:
        fixture["expected_row_members"] = expected_row_members

    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    out_path = FIXTURES_DIR / f"{fixture_name}.json"
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(fixture, fh, ensure_ascii=False, indent=2)

    print(f"\nFixture written to: {out_path}")
    print("Run tests with:  python -m unittest tests.test_row_clustering_real -v")


if __name__ == "__main__":
    main()
