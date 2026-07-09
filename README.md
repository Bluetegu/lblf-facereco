# LBLF Face Recognition

Face recognition app for historical photos (circa 1956).

![Recognise in Photo tab](assets/lblf-detect.png)

## Setup

```bash
bash setup.sh
```

## Run

```bash
source venv/bin/activate
python run.py
```

**First launch** — InsightFace automatically downloads ~300 MB of model weights to
`~/.insightface/models/buffalo_l/`. This only happens once.

Photos are auto-oriented using EXIF metadata when loaded. If any image still
looks wrong, use the **Rotate 90°** button in the Enrol/Recognise tabs.

## Configuration

Edit `settings.json` to adjust:

| Key                    | Default     | Description                                                                                                                                                                                    |
| ---------------------- | ----------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `confidence_threshold` | `0.45`      | Cosine similarity threshold (0–1). Raise to be stricter.                                                                                                                                       |
| `insightface_model`    | `buffalo_l` | InsightFace model pack. Use `buffalo_sc` for faster/smaller.                                                                                                                                   |
| `unknown_label`        | `Unknown`   | Internal label for unidentified faces (shown in UI only; never drawn on saved images).                                                                                                         |
| `annotate_role`        | `false`     | Set to `true` to print the person's role alongside their name on saved images.                                                                                                                 |
| `annotate_language`    | `"he"`      | Language for labels on saved images. `"he"` = Hebrew (enrolled name); `"en"` = English translation. If a person has no English translation the bounding box is drawn but the label is skipped. |
| `caption_include_role` | `false`     | Set to `true` to include each person's role in the blog caption.                                                                                                                               |

## Photos

Copy your scanned photos into the `photos/` folder. The file picker will open there by default.
The contents of `photos/` are excluded from the git repository.
Annotated output images and sidecar result files are saved to `photos/output/` automatically.

## Workflow

### 1. Enrol people (master photo)

Open the **Enrol Master Photo** tab, load the group photo, and draw rectangles around each face.
Enter the **Name** (Hebrew is fine) and an optional **Role** for each person.
If the photo orientation looks wrong, click **Rotate 90°** before drawing boxes.
Click **Auto-detect Faces** to let the app suggest bounding boxes automatically.

### 2. Add English translations

Open the **Manage Translations** tab.
Each enrolled person is listed with their Hebrew name on the left and an editable English name field on the right.
Fill in the English names and click **Save Translations**.
You can return here at any time to correct a spelling — no need to re-draw bounding boxes or re-run detection.

### 3. Recognise people in a photo

Open the **Recognise in Photo** tab, load a photo, and click **Detect & Recognise**.
If needed, click **Rotate 90°** before running detection.
Use the **Threshold** control above the results list to tighten/loosen matching in real time.
Lowering it can reveal likely names for faces currently shown as Unknown.
Use **Reset** to return the threshold to the default configured in `settings.json`.
The app identifies faces and shows each one in the sidebar with a confidence score.
Unknown or wrong matches can be corrected by double-clicking the entry — the selected face is
highlighted on the photo and a name field with autocomplete (from the enrolled list) opens.
If you select an enrolled name, the confidence is recalculated automatically.
If you type a new name not in the enrolled list, confidence shows as `N/A`.
Click **Save Annotated Photo** to write the result to `photos/output/` (e.g., `photo-ann-01.jpg`).
A plain-text blog caption is generated in both English and Hebrew. Use the language switcher above the caption box to view and copy either version.

### 4. Regenerate after updating translations

If you correct an English name in the Translations tab, you do **not** need to re-run face detection.
Load the photo in the Recognise tab and click **Refresh Caption** — the app reloads the saved
results with the updated translations applied, then regenerate and save a new annotated version.

## Testing

### Run the full test suite

```bash
source venv/bin/activate
python -m unittest discover -s tests -v
```

### Test modules

| Module                              | What it covers                                                                                               |
| ----------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| `tests/test_row_clustering.py`      | Synthetic regression tests for the row-clustering algorithm (edge cases, 1/2/3 rows, no-stacking, ordering). |
| `tests/test_row_clustering_real.py` | Fixture-driven tests auto-generated from real photos (see below). Runs 0 tests until fixtures are added.     |

### Capturing a regression from a real photo

When the app assigns faces to the wrong number of rows for a specific photo, capture it as a permanent fixture:

```bash
python tests/capture_regression.py photos/output/<photo>-results.json <expected_rows> [fixture_name]
```

**Example** — `master.jpg` produced 5 rows but should have 3:

```bash
python tests/capture_regression.py photos/output/master-results.json 3 master_1956
```

The script shows you what the algorithm currently produces, asks whether you also want to lock in exact per-row name assignments, and writes a self-contained fixture to `tests/fixtures/<fixture_name>.json`.

Commit the fixture file. From that point on, `python -m unittest discover -s tests` will automatically include it as a named regression test.

**Fixture format** (`tests/fixtures/*.json`):

```json
{
  "description": "master.jpg — school photo circa 1956",
  "source_file": "master-results.json",
  "faces": [{ "name": "...", "bbox": [...], ... }],
  "expected_rows": 3,
  "expected_row_members": [["Back1", "Back2"], ["Mid1"], ["Front1", "Front2"]]
}
```

`expected_row_members` is optional — if omitted only the row count is checked.

