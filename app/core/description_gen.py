"""
Generate a plain-text blog-post caption describing the people in a photo.

Faces are clustered into rows using 1-D k-means on y-centres, with an elbow
criterion to pick k automatically, followed by a no-stacking correction pass.
Rows are described top-to-bottom (back → front) and people within each row
are listed left-to-right.
"""
from __future__ import annotations

from typing import List


def _oxford_join(items: List[str]) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f", and {items[-1]}"


def _hebrew_join(items: List[str]) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} ו{items[1]}"
    return ", ".join(items[:-1]) + f", ו{items[-1]}"


# ---------------------------------------------------------------------------
# 1-D k-means helpers (no external dependencies)
# ---------------------------------------------------------------------------

def _kmeans1d(values: List[float], k: int, max_iter: int = 100) -> List[int]:
    """Assign each value to one of k clusters; return list of cluster indices."""
    # Initialise centres spread evenly across the value range
    lo, hi = min(values), max(values)
    if lo == hi:
        return [0] * len(values)
    centres = [lo + (hi - lo) * i / (k - 1) if k > 1 else (lo + hi) / 2
               for i in range(k)]

    labels = [0] * len(values)
    for _ in range(max_iter):
        # Assignment step
        new_labels = [
            min(range(k), key=lambda j, v=v: abs(v - centres[j]))
            for v in values
        ]
        if new_labels == labels:
            break
        labels = new_labels
        # Update step — recompute centres, keeping empty clusters in place
        for j in range(k):
            members = [values[i] for i, lbl in enumerate(labels) if lbl == j]
            if members:
                centres[j] = sum(members) / len(members)
    return labels


def _wcss(values: List[float], labels: List[int], k: int) -> float:
    """Within-cluster sum of squares."""
    total = 0.0
    for j in range(k):
        members = [values[i] for i, lbl in enumerate(labels) if lbl == j]
        if members:
            c = sum(members) / len(members)
            total += sum((v - c) ** 2 for v in members)
    return total


def _min_rows_from_stacking(
    faces: List[dict], overlap_fraction: float = 0.6
) -> int:
    """
    Compute the minimum number of rows implied by the no-stacking physical
    constraint: if face A is directly above face B and their x-ranges overlap,
    row(B) > row(A).

    Uses longest-path (DP) in the DAG of stacking constraints — that length is
    the absolute floor on the number of rows the photo can have.
    """
    n = len(faces)
    if n == 0:
        return 1

    def y_c(i: int) -> float:
        return (faces[i]["bbox"][1] + faces[i]["bbox"][3]) / 2

    def x_c(i: int) -> float:
        return (faces[i]["bbox"][0] + faces[i]["bbox"][2]) / 2

    def fw(i: int) -> float:
        return faces[i]["bbox"][2] - faces[i]["bbox"][0]

    # dp[i] = length of the longest stacking chain that ends at face i
    dp = [1] * n
    order = sorted(range(n), key=y_c)   # topological order: top → bottom

    for j_pos, j in enumerate(order):
        for i_pos in range(j_pos):
            i = order[i_pos]
            dist = abs(x_c(i) - x_c(j))
            thresh = overlap_fraction * (fw(i) + fw(j)) / 2
            if dist < thresh:
                # face i is above face j and they overlap → row(j) > row(i)
                dp[j] = max(dp[j], dp[i] + 1)

    return max(dp)


def _pick_k(values: List[float], start_k: int, max_k: int) -> int:
    """
    Choose k from [start_k, max_k] via the elbow / second-difference criterion.

    Normalises WCSS improvements relative to the score at start_k, so the
    elbow is found within the physically meaningful range rather than being
    dominated by the large k=1→2 step.
    """
    n = len(values)
    max_k = min(max_k, n)
    start_k = min(max(start_k, 1), max_k)

    if start_k >= max_k:
        return start_k

    scores = [
        _wcss(values, _kmeans1d(values, k), k)
        for k in range(start_k, max_k + 1)
    ]

    if len(scores) == 1:
        return start_k

    # Normalise relative to the baseline (start_k)
    s0 = scores[0] if scores[0] > 0 else 1.0
    norm = [s / s0 for s in scores]

    # improvements[i] = gain when going from k=(start_k+i) to k=(start_k+i+1)
    improvements = [norm[i] - norm[i + 1] for i in range(len(norm) - 1)]

    if len(improvements) == 1:
        # Only one option beyond start_k; take it only if it's meaningful
        return start_k + 1 if improvements[0] > 0.15 else start_k

    # Find where the improvement rate drops most sharply (largest 2nd diff)
    best_k = start_k
    best_drop = -1.0
    for i in range(1, len(improvements)):
        drop = improvements[i - 1] - improvements[i]
        if drop > best_drop:
            best_drop = drop
            best_k = start_k + i   # elbow is at this k

    return best_k


# ---------------------------------------------------------------------------
# No-stacking correction pass
# ---------------------------------------------------------------------------

def _fix_stacking(
    faces: List[dict],
    row_labels: List[int],
    overlap_fraction: float = 0.6,
) -> List[int]:
    """
    Post-processing pass: enforce the physical constraint that if face A is
    *directly above* face B (their x-ranges overlap significantly) then
    row(A) < row(B).

    Any violation is corrected by bumping the lower face's row up by 1.
    Multiple passes are run until no violations remain (at most N iterations).
    """
    n = len(faces)
    labels = list(row_labels)

    def x_centre(i: int) -> float:
        x1, _, x2, _ = faces[i]["bbox"]
        return (x1 + x2) / 2.0

    def face_width(i: int) -> float:
        x1, _, x2, _ = faces[i]["bbox"]
        return x2 - x1

    for _ in range(n):
        changed = False
        for a in range(n):
            for b in range(n):
                if a == b:
                    continue
                # A must be physically above B
                y_a = (faces[a]["bbox"][1] + faces[a]["bbox"][3]) / 2
                y_b = (faces[b]["bbox"][1] + faces[b]["bbox"][3]) / 2
                if y_a >= y_b:
                    continue
                # Check horizontal overlap
                dist = abs(x_centre(a) - x_centre(b))
                threshold = overlap_fraction * (face_width(a) + face_width(b)) / 2
                if dist >= threshold:
                    continue
                # A is above B and they overlap — row(A) must be < row(B)
                if labels[a] >= labels[b]:
                    labels[b] = labels[a] + 1
                    changed = True
        if not changed:
            break

    return labels


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def _cluster_into_rows(faces: List[dict], max_rows: int = 6) -> List[List[dict]]:
    """
    Group faces into rows using 1-D k-means on y-centres + no-stacking pass.

    Steps:
      1. Compute min_k: the minimum row count implied by the physical
         no-stacking constraints (longest chain in the stacking DAG).
      2. Run 1-D k-means + elbow starting from min_k (not from k=1).
         This prevents the large k=1→2 improvement from masking finer
         structure that only becomes visible at higher k.
      3. Merge adjacent clusters whose centres are < 0.6 × avg_face_height
         apart (prevents a gently-sloped single row being split in two).
      4. No-stacking safety pass: any face directly above another
         (horizontally overlapping) is forced into a strictly lower row.
      5. Re-label rows 0-based top-to-bottom; sort each row left-to-right.
    """
    if not faces:
        return []
    if len(faces) == 1:
        return [list(faces)]

    y_centres = [(f["bbox"][1] + f["bbox"][3]) / 2.0 for f in faces]
    avg_face_h = sum(f["bbox"][3] - f["bbox"][1] for f in faces) / len(faces)
    min_row_sep = avg_face_h * 0.6   # clusters closer than this are merged

    # Step 1 — physical lower bound on row count
    min_k = _min_rows_from_stacking(faces)

    # Step 2 — elbow search starting from min_k
    k = _pick_k(y_centres, start_k=min_k, max_k=max_rows)
    raw_labels = _kmeans1d(y_centres, k)

    # Step 3 — merge adjacent clusters that are too close together
    # Compute each cluster's mean y, sorted top-to-bottom
    unique_k = sorted(set(raw_labels))
    cluster_mean = {
        j: sum(y_centres[i] for i, lbl in enumerate(raw_labels) if lbl == j)
           / sum(1 for lbl in raw_labels if lbl == j)
        for j in unique_k
    }
    # Build a remap that collapses close neighbours into the same id
    remap_merge: dict[int, int] = {}
    current_group = unique_k[0]
    remap_merge[unique_k[0]] = current_group
    for prev, curr in zip(unique_k, unique_k[1:]):
        if cluster_mean[curr] - cluster_mean[prev] < min_row_sep:
            remap_merge[curr] = current_group   # merge into same group
        else:
            remap_merge[curr] = curr
            current_group = curr
    merged_labels = [remap_merge[lbl] for lbl in raw_labels]
    # -----------------------------------------------------------------------

    # No-stacking correction
    fixed_labels = _fix_stacking(faces, merged_labels)

    # Remap labels to 0-based integers sorted by their cluster's mean y
    unique = sorted(set(fixed_labels))
    final_remap = {old: new for new, old in enumerate(unique)}
    final_labels = [final_remap[lbl] for lbl in fixed_labels]

    # Build row lists
    num_rows = len(unique)
    rows: List[List[dict]] = [[] for _ in range(num_rows)]
    for face, lbl in zip(faces, final_labels):
        rows[lbl].append(face)

    # Sort each row left-to-right by x-centre
    for row in rows:
        row.sort(key=lambda f: (f["bbox"][0] + f["bbox"][2]) / 2)

    return rows


def _row_label(row_index: int, total_rows: int) -> str:
    """Return a human-friendly row label based on position and total count."""
    if total_rows == 1:
        return ""
    if total_rows == 2:
        return "Back row" if row_index == 0 else "Front row"
    if total_rows == 3:
        return ["Back row", "Middle row", "Front row"][row_index]
    # 4+ rows: generic numbering
    return f"Row {row_index + 1}"


def _row_label_he(row_index: int, total_rows: int) -> str:
    """Return a Hebrew row label based on position and total count."""
    if total_rows == 1:
        return ""
    if total_rows == 2:
        return "שורה אחורית" if row_index == 0 else "שורה קדמית"
    if total_rows == 3:
        return ["שורה אחורית", "שורה אמצעית", "שורה קדמית"][row_index]
    return f"שורה {row_index + 1}"


def _generate_description_en(
    recognized_faces: List[dict],
    year_hint: str,
    unknown_label: str,
    include_role: bool,
) -> str:
    if not recognized_faces:
        prefix = f"A photograph taken {year_hint}." if year_hint else "A photograph."
        return prefix + " No people were identified in this image."

    total = len(recognized_faces)
    unknown_count = sum(1 for f in recognized_faces if f["name"] == unknown_label)
    known_faces = [f for f in recognized_faces if f["name"] != unknown_label]

    sentences = []

    intro_count = "one person" if total == 1 else f"{total} people"
    if year_hint:
        sentences.append(f"This photograph, taken {year_hint}, features {intro_count}.")
    else:
        sentences.append(f"This photograph features {intro_count}.")

    if known_faces:
        rows = _cluster_into_rows(known_faces)
        total_rows = len(rows)

        for i, row in enumerate(rows):
            label = _row_label(i, total_rows)
            name_parts = []
            for face in row:
                display = face.get("name_en", "").strip() or face["name"]
                entry = display
                if include_role and face.get("role"):
                    entry += f" ({face['role']})"
                name_parts.append(entry)

            joined = _oxford_join(name_parts)
            if label:
                sentences.append(f"{label} (left to right): {joined}.")
            else:
                if len(name_parts) > 1:
                    sentences.append(f"From left to right: {joined}.")
                else:
                    sentences.append(f"Pictured: {joined}.")

    if unknown_count > 0:
        person_word = "person" if unknown_count == 1 else "people"
        sentences.append(
            f"{unknown_count} additional {person_word} in the photograph could not be identified."
        )

    return " ".join(sentences)


def _generate_description_he(
    recognized_faces: List[dict],
    year_hint: str,
    unknown_label: str,
    include_role: bool,
) -> str:
    if not recognized_faces:
        prefix = f"תצלום זה צולם בשנת {year_hint}." if year_hint else "תצלום."
        return prefix + " לא זוהו אנשים בתמונה זו."

    total = len(recognized_faces)
    unknown_count = sum(1 for f in recognized_faces if f["name"] == unknown_label)
    known_faces = [f for f in recognized_faces if f["name"] != unknown_label]

    sentences = []

    intro_count = "אדם אחד" if total == 1 else f"{total} אנשים"
    if year_hint:
        sentences.append(f"בתצלום זה, שצולם בשנת {year_hint}, מופיעים {intro_count}.")
    else:
        sentences.append(f"בתצלום זה מופיעים {intro_count}.")

    if known_faces:
        rows = _cluster_into_rows(known_faces)
        total_rows = len(rows)

        for i, row in enumerate(rows):
            label = _row_label_he(i, total_rows)
            name_parts = []
            for face in row:
                entry = face["name"]
                if include_role and face.get("role"):
                    entry += f" ({face['role']})"
                name_parts.append(entry)

            joined = _hebrew_join(name_parts)
            if label:
                sentences.append(f"{label} (משמאל לימין): {joined}.")
            else:
                if len(name_parts) > 1:
                    sentences.append(f"משמאל לימין: {joined}.")
                else:
                    sentences.append(f"בתמונה: {joined}.")

    if unknown_count > 0:
        sentences.append(f"{unknown_count} אנשים נוספים בתצלום לא זוהו.")

    return " ".join(sentences)


def generate_description(
    recognized_faces: List[dict],
    img_width: int = 1000,
    year_hint: str = "",
    language: str = "en",
) -> str:
    """
    Build a natural-language blog caption from recognition results.

    recognized_faces items: {"bbox": (x1,y1,x2,y2), "name": str, "name_en": str,
                              "role": str, "confidence": float|str}
    """
    from app.data.settings import load_settings
    settings = load_settings()
    unknown_label = settings.get("unknown_label", "Unknown")
    include_role = settings.get("caption_include_role", False)

    lang = (language or "en").strip().lower()
    if lang == "he":
        return _generate_description_he(
            recognized_faces,
            year_hint=year_hint,
            unknown_label=unknown_label,
            include_role=include_role,
        )

    return _generate_description_en(
        recognized_faces,
        year_hint=year_hint,
        unknown_label=unknown_label,
        include_role=include_role,
    )


def generate_descriptions(
    recognized_faces: List[dict],
    img_width: int = 1000,
    year_hint: str = "",
) -> dict[str, str]:
    """Generate both English and Hebrew captions in one pass."""
    return {
        "en": generate_description(
            recognized_faces,
            img_width=img_width,
            year_hint=year_hint,
            language="en",
        ),
        "he": generate_description(
            recognized_faces,
            img_width=img_width,
            year_hint=year_hint,
            language="he",
        ),
    }

