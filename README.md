# Kamtary AI — Pear Freshness & Spoilage Prediction

A STEM project that uses images and environmental sensors to estimate how fresh a pear is
and how long it will last.

## Inputs

| # | Input | Hardware | Format |
|---|-------|----------|--------|
| 1 | Pear image | ESP32-CAM | JPEG |
| 2 | Hibiscus (roselle) indicator image | ESP32-CAM | JPEG |
| 3 | Temperature (°C) | AM2320 | number |
| 4 | Relative humidity (%) | AM2320 | number |

The hibiscus indicator works because roselle anthocyanins change color with pH. Gases
released as fruit ripens/spoils can shift that color, so the indicator's color is a
chemical clue that the camera can read.

## Planned outputs

- Pear ripeness stage (e.g. unripe / ripe / overripe)
- Freshness condition (fresh / declining / spoiled)
- Visible spoilage indicators (dark spots, mold, bruising)
- Estimated remaining shelf life (hours)

## Architecture

```
 ESP32-CAM + AM2320          (later: sends data over Wi-Fi)
        │
        ▼
 src/capture  src/sensors    ← get images & readings (from files now, ESP32 later)
        │
        ▼
 src/preprocessing           ← resize/normalize images, extract indicator color, clean sensor data
        │
        ▼
 src/models                  ← TensorFlow image model + simple shelf-life model
        │
        ▼
 src/prediction              ← combines everything into one prediction result
        │
        ▼
 app/ (Streamlit)            ← dashboard
```

Each stage is a separate folder with one job. This is the key decision for connecting the
ESP32 later: only `src/capture` and `src/sensors` need to change (from "read a file" to
"request from ESP32"). Everything downstream stays the same.

## Folder structure

```
Kamtary-AI/
├── data/
│   ├── real/               REAL measurements only (from your hardware)
│   │   ├── pear_images/
│   │   ├── hibiscus_images/
│   │   └── sensor_logs/    CSV: timestamp, temperature_c, humidity_pct
│   ├── sample/             SAMPLE/test data only — never used to claim accuracy
│   ├── pilot/              PILOT test of the rig (PILOT_ file names) — never used for training
│   ├── image_dataset/      REAL pear photos for a future image classifier (labels.csv + 6 class folders)
│   └── processed/          generated files (resized images, features); safe to delete
├── src/
│   ├── capture/            camera image acquisition
│   ├── sensors/            AM2320 readings
│   ├── preprocessing/      OpenCV + data cleaning
│   ├── models/             model definitions & training code
│   └── prediction/         combine models → final result
├── app/                    Streamlit dashboard
├── models/                 saved trained model files
├── notebooks/              experiments / exploration
├── tests/                  automated checks
├── requirements.txt
└── README.md
```

## Real vs sample data (important)

- `data/real/` holds only data captured by the actual hardware.
- `data/sample/` holds placeholder data used only to check that code runs.
- A model's accuracy will only be reported when it is trained and tested on real data,
  with a test set the model never saw during training.

## Honest limits

- Shelf-life prediction needs **time-series data**: photograph the same pears repeatedly
  (e.g. every few hours) until they spoil, logging temperature and humidity throughout.
  Without that, shelf life cannot be learned, only guessed.
- With a small dataset, simple methods (color features + linear regression) may beat
  deep learning. We will compare honestly.

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Running the dashboard (Phase 1: data inspection)

From the project folder:

```powershell
.venv\Scripts\Activate.ps1
streamlit run app/dashboard.py
```

Your browser opens at http://localhost:8501. Stop the app with `Ctrl+C` in the terminal.

The sidebar switches between **Real measurements** (`data/real/`) and **Sample / test data**
(`data/sample/`). A green or orange banner always shows which one you are looking at.
The dashboard only displays data; it makes **no AI predictions**.

**Where to put your data**

| Data | Folder | Format |
|------|--------|--------|
| Pear photos | `data/real/pear_images/` | `.jpg`, `.jpeg`, `.png`, `.bmp` |
| Hibiscus indicator photos | `data/real/hibiscus_images/` | same |
| Sensor logs | `data/real/sensor_logs/` | `.csv`, see below |

Sensor CSV format (header required; extra columns are ignored):

```
timestamp,temperature_c,humidity_pct
2026-11-29 14:30:00,22.4,61.0
```

Rows with unreadable values, or values outside the AM2320 range (−40 to 80 °C,
0 to 100 % RH), are **skipped and reported**. They are never filled in or guessed.

**Running the tests**

```powershell
python -m unittest discover tests -v
```

## Image analysis (Phase 2)

Open the **Image analysis** section in the dashboard. Everything here is classical OpenCV
image processing. **No machine-learning model is used and nothing is predicted.**

**Pear**
1. *Find the pear*: background is plain grey/white (low saturation) and the pear is colorful,
   so Otsu's method on the saturation channel separates them. Morphological opening removes thin
   parts (stem); only the largest region is kept.
2. *Measure color* inside the pear only: mean ± spread of R, G, B, hue, saturation, value, plus
   histograms (color distribution).
3. *Dark-spot candidates (exploratory)*: pixels darker than 75 % of the pear's own median
   brightness with a brown/orange/yellow hue, ignoring the shadowed rim and tiny specks.
   Settings are adjustable in the dashboard.
   - A dark region is **not proof of spoilage**: it can be a bruise, natural speckles, shadow, or dirt.
   - Limitation: a pear that is brown all over is not "darker than itself", so it can be under-counted.

**Hibiscus indicator**
1. Isolate the most colorful region (the liquid) the same way; fall back to the whole image if none.
2. Report average RGB/HSV and the dominant colors (k-means clustering).
3. **No pH or freshness is inferred.** Indicator color depends on the extract, concentration,
   lighting, and camera, so color→pH must be calibrated with solutions of known pH first.

Units: RGB 0-255, hue in degrees 0-360 (averaged as an angle, so red at 350° and 10° averages
to 0°, not 180°), saturation and value in %.

## Dataset metadata (Phase 3)

Each data source has its own metadata file, kept completely separate:
`data/real/metadata.csv` (real observations) and `data/sample/metadata.csv` (test only).
**One row = one observation**: a pear photo and an indicator photo taken at the same time,
with the sensor reading at that moment.

| Column | Required | Rule |
|--------|----------|------|
| `sample_id` | yes | Unique; letters, digits, `_`, `-` only (e.g. `P01_T024` = pear 1 at hour 24) |
| `observation_timestamp` | yes | `YYYY-MM-DD HH:MM[:SS]`; must be a real date, not in the future |
| `pear_image_filename` | yes | File name only (no folders); must exist in `pear_images/` |
| `hibiscus_image_filename` | yes | File name only; must exist in `hibiscus_images/` |
| `temperature_c` | yes | Number, −40 to 80 (AM2320 range) |
| `humidity_pct` | yes | Number, 0 to 100 |
| `observed_visual_condition` | for training | What a **person** saw: `unripe`, `ripe`, `overripe`, `bruised`, `moldy`, `rotten`, `uncertain`; blank = not labeled yet |
| `notes` | no | Free text |

Fill it in by hand (Excel → *Save as CSV UTF-8*). The **Dataset overview** section validates it and
lists every problem with its CSV line number. Nothing is corrected or labeled automatically.
A "blank draft" download lists your pear images with all other fields empty, as a starting point.

## Collecting real data (Phase 4)

Before the first real observation, read and print:

| Document | What it is |
|----------|------------|
| [docs/data_collection_protocol.md](docs/data_collection_protocol.md) | The full protocol: pear IDs, schedule, photography rig, sensor readings, stop rule, keeping real and simulated data apart |
| [docs/observation_guide.md](docs/observation_guide.md) | How to choose a visual condition label (and why it is **not** a food-safety test) |
| [docs/observation_sheet.html](docs/observation_sheet.html) | Printable sheets (open in a browser, print in landscape): setup record, pear registry, observation sheet (same columns as `metadata.csv`), control indicator log |
| [docs/pilot_test_checklist.md](docs/pilot_test_checklist.md) | **Do this first:** 8-step physical pilot test of camera, sensor, clock, naming and analysis. Files go in `data/pilot/` (dashboard source **Pilot test**), never `data/real/` |
| `docs/templates/*.csv` | Header-only CSV templates for `metadata.csv`, `pear_registry.csv`, `control_indicator_log.csv` |

Naming used by the protocol: `sample_id` = `P01_T012` (pear 1, 12 h after its first observation);
photos `P01_T012_pear.jpg` and `P01_T012_hib.jpg`.

**Real/sample guard:** for `data/real/`, the validator reports an error for any file name or
`sample_id` containing `SAMPLE`, `SIMULATED`, `NOT_REAL`, `FAKE` or `PILOT`.

The metadata schema is unchanged. Pear facts (variety, purchase date) go in `pear_registry.csv`, and
control indicators (no pear) go in `control_indicator_log.csv`. These two files are not validated yet.

## Image classification dataset (preparation)

A **separate** folder for still photos of real pears, for a future image classifier.
It is not part of `data/real`, `data/sample` or `data/pilot`, and no model is trained yet.

```
data/image_dataset/
  labels.csv     one row per image, filled in by a person
  unripe/  ripe/  overripe/  bruised/  moldy/  rotten/     the image files (JPG, JPEG, PNG)
```

`labels.csv` columns: `image_filename, pear_id, class_label, observation_date, image_source, verified_by, notes`
(template: `docs/templates/image_labels_template.csv`).

- **Labels come only from `labels.csv`.** The folder is cross-checked against the label but never
  assigns it; file names and model predictions are never used as labels.
- `image_source` must be `own_camera`, `kamtary_rig` or `collaborator` (real pears, known people).
- All photos of one pear share a `pear_id`, so a pear is always entirely in training or testing.
- Duplicate file names (any folder, any case), the same photo under two names, and sample/pilot
  images (by name or by identical content) are errors.

Check it:
```powershell
python -m src.dataset.image_dataset
```
It prints images and distinct pears per class, every error with its line, and **READY** only when
there are no errors and every class has at least 3 different pears.

## Internet demonstration images (`data/demo_image_dataset/`)

Images downloaded from the internet (e.g. Wikimedia Commons) for **demonstration only**. They are
kept apart from every other dataset and are never real training data or evidence of accuracy.

- Labels come **only** from `sources.csv` (`image_filename, class_label, source_url, license, source_name`);
  a folder name such as `Rotten/` never labels an image.
- Inspect it (read-only, changes nothing):
  ```powershell
  python -m src.dataset.demo_image_dataset
  ```
  Each image is reported as eligible or not, with reasons (no `sources.csv` row, no license,
  folder/label disagreement, not in a class folder, no fruit found).
- Copies of these images are rejected by the `data/image_dataset/` validator (content check).

**`rotten` vs `moldy`:** `rotten` = visible rot/decay **without** visible mold (renamed from
`spoiled`, same meaning); `moldy` = any visible mold. Rotten never implies mold.

## Code map

| File | Job |
|------|-----|
| `src/config.py` | All folder paths and sensor limits in one place |
| `src/capture/image_loader.py` | Find images in a folder; load one safely |
| `src/sensors/csv_loader.py` | Load, validate, and summarize sensor CSVs |
| `src/preprocessing/color_utils.py` | Shared color math: stats, histograms, segmentation, k-means |
| `src/preprocessing/pear_analysis.py` | Pear color + exploratory dark-spot detection |
| `src/preprocessing/hibiscus_analysis.py` | Indicator color measurements |
| `app/dashboard.py` | Streamlit page (display only, no data logic) |
| `app/analysis_views.py` | Display code for the Image analysis section |
| `src/dataset/validation.py` | Load and check `metadata.csv` (one function per rule) |
| `src/dataset/image_dataset.py` | Validate `data/image_dataset/` (labels, duplicates, demo data, pear groups) and report readiness |
| `src/dataset/demo_image_dataset.py` | Read-only inspection of the internet demonstration images (eligibility per image) |
| `app/dataset_view.py` | Display code for the Dataset overview section |
| `src/models/knn_demo.py` | **Demonstration** KNN (k=1) on 5 pear features, trained on the 4 sample images only; refuses `data/real/` |
| `app/demo_prediction_view.py` | Display code for the Demo prediction section |
| `src/evaluation/metrics.py` | Classification (accuracy, confusion matrix, precision, recall, F1, F2, ROC/ROC-AUC, micro/macro/weighted) and regression (R², MAE, RMSE) metrics; unavailable = `None`, never 0 |
| `src/evaluation/readiness.py` | Gatekeeper: verified labels only, no SAMPLE/PILOT data, pear-grouped stratified splits, leakage checks, "Insufficient validated data" |
| `app/evaluation_view.py` | Display code for the Model evaluation section |
| `tests/test_loaders.py` | Automated checks for the loaders |
| `tests/test_image_analysis.py` | Automated checks for image processing |
| `tests/test_dataset_validation.py` | Automated checks for every metadata rule |
| `tests/test_knn_demo.py` | Automated checks for the demonstration KNN (behaviour only, no accuracy claims) |
| `tests/test_evaluation.py` | Known-value metric tests, missing classes, missing labels, leakage, insufficient data |
| `tests/test_image_dataset.py` | Checks for every image-dataset rule |
| `tests/test_rotten_class.py` | Rotten class, rotten/mold availability, rejection, internet-demo separation |

## Roadmap

1. ✅ Project structure, requirements, architecture
2. ✅ Load and display images + sensor CSV in Streamlit
3. ✅ OpenCV image analysis (pear color, spot candidates; hibiscus indicator color)
4. ✅ Dataset metadata format + validation
5. ✅ Real data collection protocol (collection itself is done by hand)
6. Train and evaluate the ripeness/freshness image model
7. Shelf-life model from time-series data
8. Connect ESP32 over Wi-Fi
