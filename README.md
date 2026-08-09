# TerraLens

**Protect more land by knowing where to look first.**

TerraLens is an environmental screening tool that helps small teams review overhead imagery for land-cover patterns and possible change. It turns an image into a clear first-pass assessment so limited expert time can be focused on the locations showing the strongest signals.

TerraLens is designed for screening and prioritization. It does not replace a geospatial specialist or provide an official land-use determination.

## The problem

Satellite imagery can reveal changes in forests, waterways, farms, and built environments, but interpreting it usually requires specialized expertise. Small environmental organizations often have more imagery than their experts can review manually.

A basic classifier does not fully solve this problem. A single label gives users no way to understand uncertainty, inspect what influenced the result, or decide whether a location deserves further investigation.

## The solution

TerraLens provides an understandable first-pass review of overhead imagery. It can:

- identify the three most likely land-cover categories;
- show calibrated confidence and uncertainty;
- produce a review overlay highlighting influential image regions;
- retrieve visually similar reference scenes;
- compare aligned before and after images;
- calculate a change score and generate a visual difference map; and
- clearly communicate when expert review is still required.

Supported categories are Annual Crop, Forest, Herbaceous Vegetation, Highway, Industrial, Pasture, Permanent Crop, Residential, River, and Sea or Lake.

## Quick start

The trained model and production website are included in this repository. You do not need to download the dataset, retrain the model, or install Node.js.

### Requirements

- Python 3.10, 3.11, or 3.12
- Git
- Approximately 500 MB of free space for the Python environment

On the GitHub repository page, select **Code**, choose **HTTPS**, and copy the displayed repository URL. Replace `REPOSITORY_URL` in the commands below with that URL.

### Windows PowerShell

```powershell
git clone REPOSITORY_URL
cd terralens

python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

python app.py
```

### macOS or Linux

```bash
git clone REPOSITORY_URL
cd terralens

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt

python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) after the server starts.

To stop the server, return to the terminal and press `Ctrl+C`.

## How to use TerraLens

### Analyze one image

1. Keep **Analyze** selected.
2. Upload a JPG, PNG, or WebP overhead image, or choose one of the included examples.
3. Select **Review image**.
4. Review the primary category, alternative categories, uncertainty, review overlay, and similar scenes.

### Compare two images

1. Select **Compare**.
2. Upload a before image and an after image.
3. Make sure both images show the same location and are aligned as closely as possible.
4. Select **Compare images**.
5. Review the change score, category transition, and visual difference map.

The maximum upload size is 8 MB per request.

## How it works

```text
Overhead image
      |
      v
Resize to 64 x 64 RGB
      |
      v
Extract color, spatial, edge, and texture features
      |
      v
Land-cover classifier
      |
      +--> calibrated top-three probabilities
      +--> uncertainty and review status
      +--> occlusion-based review overlay
      +--> similar-scene retrieval
```

The backend extracts RGB and HSV color distributions, coarse spatial layout, edge patterns, and frequency-based texture information. A gradient-boosted classifier converts these features into land-cover probabilities. Temperature scaling calibrates the probabilities.

The review overlay hides small image regions one at a time and measures how much the prediction changes. Regions that affect the result most strongly receive more emphasis.

Compare mode processes both images through the same pipeline. It combines feature-space distance with any category transition to produce a change score. It also creates a pixel-level difference overlay. This score is a screening signal, not proof that a specific environmental event occurred.

## Model and dataset

TerraLens uses the 64 x 64 RGB version of the EuroSAT dataset, which contains 27,000 Sentinel-2 image patches from Europe.

- Held-out evaluation images: 5,400
- Overall held-out accuracy: 91.6%
- Model artifact: `artifacts/terralens.joblib`
- Model details: `artifacts/model_card.json`

The included artifact is ready for inference. Reproduction instructions are available in the [Training the model](#training-the-model-optional) section.

## Run the tests

With the virtual environment active:

```bash
python -m pytest -q
```

The test suite checks feature extraction, model readiness, analysis, comparison, public examples, and invalid upload handling.

## Project structure

```text
app.py                       Flask server and API routes
terralens/features.py        Image preparation and feature extraction
terralens/service.py         Classification, overlays, retrieval, and comparison
artifacts/terralens.joblib   Included trained model
artifacts/model_card.json    Evaluation metrics and limitations
frontend/src/                React source code
static/app/                  Prebuilt frontend served by Flask
static/demo/                 Included example and reference images
tests/                       Automated tests
scripts/                     Dataset download and training scripts
requirements.txt             Python dependencies
```

## API endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Confirm that the model is available |
| `GET` | `/api/model-card` | Return evaluation metrics and limitations |
| `POST` | `/api/analyze` | Analyze multipart field `image` |
| `POST` | `/api/compare` | Compare multipart fields `before` and `after` |

## Frontend development

This section is only needed when changing the React interface. Judges can skip it.

Requirements: Node.js 20 or newer and pnpm.

```bash
cd frontend
pnpm install
pnpm dev
```

The development server proxies API requests to Flask at `http://127.0.0.1:5000`. Keep Flask running in a separate terminal.

Build the frontend that Flask serves:

```bash
pnpm build
```

## Training the model (optional)

Training is not required to run TerraLens.

Download the official EuroSAT RGB archive:

```bash
python scripts/download_data.py
```

Train on the complete dataset:

```bash
python scripts/train_model.py
```

For a faster development experiment:

```bash
python scripts/train_model.py --limit-per-class 500
```

Training uses a fixed random seed, a stratified 80/20 split, a held-out evaluation set, and temperature scaling.

## Limitations and responsible use

- TerraLens assigns an image-level category. It does not draw object, property, or legal boundaries.
- EuroSAT imagery comes from Europe, so the reported accuracy does not establish global performance.
- Image quality, season, location, cloud cover, and alignment can affect results.
- Confidence represents model uncertainty and is not a guarantee of correctness.
- Compare mode requires images of the same aligned location.
- A change score does not prove deforestation, flooding, construction, or another event.
- Results should be confirmed with source imagery, local context, and qualified human review.

## Troubleshooting

### `python` is not recognized

Install Python 3.10 through 3.12 and enable the option to add Python to your system PATH. On macOS or Linux, try `python3` instead of `python`.

### PowerShell blocks virtual-environment activation

Run this once in the current PowerShell window, then activate the environment again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

### Port 5000 is already in use

Windows PowerShell:

```powershell
$env:PORT="8000"
python app.py
```

macOS or Linux:

```bash
PORT=8000 python app.py
```

Then open `http://127.0.0.1:8000`.

### The model is reported as unavailable

Confirm that `artifacts/terralens.joblib` exists after cloning. The file is included in the repository and training should not be necessary.

## Data and license

- EuroSAT dataset: [Zenodo](https://doi.org/10.5281/zenodo.7711810)
- EuroSAT source repository: [phelber/EuroSAT](https://github.com/phelber/EuroSAT)
- EuroSAT paper: [IEEE JSTARS](https://doi.org/10.1109/JSTARS.2019.2918242)
- Project code: [MIT License](LICENSE)

TerraLens was created for Iris Hacks IV. EuroSAT imagery remains subject to its original source terms.
