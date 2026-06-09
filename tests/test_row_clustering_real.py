"""
Fixture-driven regression tests for _cluster_into_rows.

Each JSON file in tests/fixtures/ is loaded as a separate test case.
New fixtures are added by running:

    python tests/capture_regression.py <sidecar_json> <expected_rows> [name]

Fixture schema
--------------
{
  "description":          str   — human-readable label shown in test output
  "source_file":          str   — original sidecar filename (informational)
  "faces":                list  — [{name, name_en, role, bbox}, ...]
  "expected_rows":        int   — how many rows the algorithm should produce
  "expected_row_members": list  — optional; [[name, ...], ...]  (ordered top→bottom,
                                  left→right within each row)
}

If "expected_row_members" is present, the test also checks exact membership and
ordering.  If absent, only the row count is checked.
"""
from __future__ import annotations

import json
import sys
import os
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.description_gen import _cluster_into_rows

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _load_fixtures() -> list[tuple[str, dict]]:
    """Return (fixture_name, fixture_dict) for every .json in fixtures/."""
    if not FIXTURES_DIR.exists():
        return []
    return [
        (p.stem, json.loads(p.read_text(encoding="utf-8")))
        for p in sorted(FIXTURES_DIR.glob("*.json"))
    ]


class RealPhotoRowClusteringTests(unittest.TestCase):
    pass  # test methods are added dynamically below


def _make_test(fixture_name: str, fixture: dict):
    """Return a test method for one fixture."""

    def test_method(self: unittest.TestCase) -> None:
        faces = fixture["faces"]
        expected_rows = fixture["expected_rows"]
        description = fixture.get("description", fixture_name)

        rows = _cluster_into_rows(faces)
        actual_count = len(rows)

        self.assertEqual(
            actual_count,
            expected_rows,
            f"\n[{description}]\n"
            f"Expected {expected_rows} rows, got {actual_count}.\n"
            f"Actual rows:\n"
            + "\n".join(
                f"  Row {i+1}: {[f['name'] for f in row]}"
                for i, row in enumerate(rows)
            ),
        )

        if "expected_row_members" in fixture:
            for i, (actual_row, expected_names) in enumerate(
                zip(rows, fixture["expected_row_members"])
            ):
                if not expected_names:
                    continue  # blank row spec → skip membership check
                actual_names = [f["name"] for f in actual_row]
                self.assertEqual(
                    actual_names,
                    expected_names,
                    f"\n[{description}]\n"
                    f"Row {i+1} membership/order mismatch.\n"
                    f"  Expected: {expected_names}\n"
                    f"  Got:      {actual_names}",
                )

    test_method.__name__ = f"test_{fixture_name}"
    test_method.__doc__ = fixture.get("description", fixture_name)
    return test_method


# Dynamically attach one test method per fixture
for _name, _fixture in _load_fixtures():
    _method = _make_test(_name, _fixture)
    setattr(RealPhotoRowClusteringTests, _method.__name__, _method)


if __name__ == "__main__":
    unittest.main(verbosity=2)
