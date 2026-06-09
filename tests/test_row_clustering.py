"""
Regression tests for app.core.description_gen._cluster_into_rows.

Run with:
    python -m pytest tests/
  or
    python -m unittest discover -s tests

Each test documents the *intent* of the expected behaviour so that if a future
algorithm change causes a regression the failure message explains why the case
matters.
"""
import sys
import os
import unittest

# Ensure the project root is on sys.path when running directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.description_gen import _cluster_into_rows


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_face(name: str, cx: int, cy: int, w: int = 80, h: int = 80) -> dict:
    """Create a minimal face dict from a centre point and box size."""
    half_w, half_h = w // 2, h // 2
    return {
        "name": name,
        "name_en": name,
        "role": "",
        "bbox": (cx - half_w, cy - half_h, cx + half_w, cy + half_h),
    }


def _row_names(rows):
    """Return a list-of-lists of names for easy assertion."""
    return [[f["name"] for f in row] for row in rows]


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestRowClustering(unittest.TestCase):

    # --- Edge cases ---------------------------------------------------------

    def test_empty_input(self):
        """Empty input must return an empty list, not raise."""
        self.assertEqual(_cluster_into_rows([]), [])

    def test_single_face(self):
        """A single face is always one row."""
        faces = [_make_face("Alice", 200, 300)]
        rows = _cluster_into_rows(faces)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0]["name"], "Alice")

    # --- Single row ---------------------------------------------------------

    def test_single_row_flat(self):
        """Five faces at the same y must not be split into multiple rows."""
        faces = [_make_face(f"P{i}", 100 + i * 120, 300) for i in range(5)]
        rows = _cluster_into_rows(faces)
        self.assertEqual(len(rows), 1,
            "Flat single row was incorrectly split into multiple rows")

    def test_single_row_gentle_slope(self):
        """
        A slight diagonal (y increases by 5px per face, face height 80px) must
        still be treated as one row, not two.
        """
        faces = [_make_face(f"P{i}", 100 + i * 120, 300 + i * 5) for i in range(5)]
        rows = _cluster_into_rows(faces)
        self.assertEqual(len(rows), 1,
            "Gently sloped single row was incorrectly split")

    def test_single_row_left_to_right_order(self):
        """Faces within a row must be sorted left-to-right."""
        # Create in reverse x order
        faces = [_make_face(f"P{i}", 500 - i * 100, 300) for i in range(5)]
        rows = _cluster_into_rows(faces)
        x_centres = [(f["bbox"][0] + f["bbox"][2]) / 2 for f in rows[0]]
        self.assertEqual(x_centres, sorted(x_centres),
            "Row is not sorted left-to-right")

    # --- Two rows -----------------------------------------------------------

    def test_two_rows_clearly_separated(self):
        """
        Two groups of faces with a large vertical gap (~240px, face height 80px)
        must produce exactly 2 rows.
        """
        back  = [_make_face(f"B{i}", 100 + i * 120,  120) for i in range(4)]
        front = [_make_face(f"F{i}", 100 + i * 120,  360) for i in range(4)]
        rows = _cluster_into_rows(back + front)
        self.assertEqual(len(rows), 2,
            "Two clearly separated groups should produce 2 rows")
        # Back row (lower y) should be first
        self.assertTrue(all(f["name"].startswith("B") for f in rows[0]),
            "First row should be the back (higher up) row")
        self.assertTrue(all(f["name"].startswith("F") for f in rows[1]),
            "Second row should be the front (lower) row")

    def test_two_rows_correct_order(self):
        """Rows must be ordered top-to-bottom (back before front)."""
        back  = [_make_face("Back",  200, 100)]
        front = [_make_face("Front", 200, 400)]
        rows = _cluster_into_rows(back + front)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0][0]["name"], "Back")
        self.assertEqual(rows[1][0]["name"], "Front")

    # --- Three rows ---------------------------------------------------------

    def test_three_rows_standard(self):
        """
        Classic group photo: 3 rows of 3, evenly spaced (gap ~160px, face
        height 80px) must produce exactly 3 rows in the right order.
        """
        faces = (
            [_make_face(f"B{i}", 100 + i * 120,  120) for i in range(3)] +
            [_make_face(f"M{i}", 100 + i * 120,  280) for i in range(3)] +
            [_make_face(f"F{i}", 100 + i * 120,  440) for i in range(3)]
        )
        rows = _cluster_into_rows(faces)
        self.assertEqual(len(rows), 3,
            "Three clearly separated rows should produce 3 rows")
        prefixes = ["B", "M", "F"]
        for i, prefix in enumerate(prefixes):
            self.assertTrue(all(f["name"].startswith(prefix) for f in rows[i]),
                f"Row {i} should contain only '{prefix}' faces")

    def test_three_rows_uneven_spacing(self):
        """
        Uneven gaps (back–middle gap 200px, middle–front gap 100px, face
        height 80px) must still resolve to 3 rows.
        """
        faces = (
            [_make_face(f"B{i}", 100 + i * 120,  100) for i in range(3)] +
            [_make_face(f"M{i}", 100 + i * 120,  300) for i in range(3)] +
            [_make_face(f"F{i}", 100 + i * 120,  400) for i in range(3)]
        )
        rows = _cluster_into_rows(faces)
        self.assertEqual(len(rows), 3,
            "Uneven spacing should not collapse rows")

    # --- No-stacking constraint ---------------------------------------------

    def test_no_stacking_direct_above(self):
        """
        If face A is directly above face B (same x, large y difference) they
        must be in different rows even if k-means would otherwise merge them.
        """
        # Two faces at the same x — physically one above the other
        above = _make_face("Above", 200, 100)
        below = _make_face("Below", 200, 300)
        rows = _cluster_into_rows([above, below])
        self.assertEqual(len(rows), 2,
            "Vertically stacked faces must be in separate rows")
        self.assertEqual(rows[0][0]["name"], "Above")
        self.assertEqual(rows[1][0]["name"], "Below")

    def test_no_stacking_does_not_split_non_overlapping(self):
        """
        Two faces at different x positions (no horizontal overlap) that happen
        to have different y positions should remain in one row if their y
        difference is within single-row tolerance.
        """
        left  = _make_face("Left",  100, 200)   # cx=100
        right = _make_face("Right", 600, 240)   # cx=600, far apart horizontally
        rows = _cluster_into_rows([left, right])
        self.assertEqual(len(rows), 1,
            "Non-overlapping faces with small y difference should share a row")

    # --- Left-to-right ordering within rows ---------------------------------

    def test_left_to_right_within_multi_rows(self):
        """Every row must be sorted by x-centre regardless of input order."""
        faces = (
            [_make_face(f"B{i}", 400 - i * 100, 100) for i in range(4)] +  # reversed
            [_make_face(f"F{i}", 400 - i * 100, 350) for i in range(4)]
        )
        rows = _cluster_into_rows(faces)
        self.assertEqual(len(rows), 2)
        for row in rows:
            xs = [(f["bbox"][0] + f["bbox"][2]) / 2 for f in row]
            self.assertEqual(xs, sorted(xs), "Row is not sorted left-to-right")


if __name__ == "__main__":
    unittest.main(verbosity=2)
