# TerraLens

**Understand the ground from above.** TerraLens turns RGB satellite imagery into explainable, uncertainty-aware land-use evidence.

TerraLens was built for Iris Hacks IV. It uses the public EuroSAT RGB dataset to deliver an end-to-end environmental image-triage experience rather than a bare classification demo.

## What it does

- Classifies an uploaded satellite tile into 10 EuroSAT land-cover classes.
- Returns the top three possibilities instead of forcing one answer.
- Calibrates confidence and routes uncertain cases to human review.
- Generates an occlusion heatmap showing influential image regions.
- Retrieves visually similar EuroSAT evidence.
- Compares aligned before/after imagery for possible semantic change.
- Publishes model metrics and limitations directly in the interface.

> TerraLens is a screening and educational tool. It does not provide an official land-use determination or prove environmental change.

## Why it matters

Satellite imagery contains useful environmental information, but interpreting it typically requires specialized expertise. Many AI demos compound the problem by showing a label without evidence. TerraLens makes the analysis legible: alternatives, visual evidence, comparable samples, and uncertainty all appear together.

## Quick start in VS Code

1. Clone or open this repository in VS Code.
2. Create a virtual environment:

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. Start the web app:

   ```powershell
   python app.py
   ```

4. Open `http://127.0.0.1:5000`.

The trained artifact and representative demo images are included, so training is not required to run the app.

## Reproduce the model

Download the official EuroSAT RGB archive from Zenodo and verify its checksum:

```powershell
python scripts/download_data.py
```

Train on the full dataset:

```powershell
python scripts/train_model.py
```

For a faster experiment:

```powershell
python scripts/train_model.py --limit-per-class 500
```

The script uses a fixed random seed, a stratified 80/20 split, temperature scaling, and a held-out test set. The included artifact uses all 27,000 EuroSAT RGB images, with 21,600 training examples and 5,400 held-out evaluation examples. It writes:

- `artifacts/terralens.joblib` — complete inference artifact.
- `artifacts/model_card.json` — metrics and limitations.
- `static/demo/` — representative evidence images.

## Architecture

```text
Satellite image
    ↓
Color + spatial + texture feature extraction
    ↓
Gradient-boosted land-cover classifier
    ├── Temperature-scaled probabilities
    ├── Occlusion influence map
    ├── Nearest-example retrieval
    └── Human-review decision
```

Compare Mode passes two images through the same pipeline, evaluates their feature-space distance, and creates a visual difference map. The images must cover the same aligned location for the result to be meaningful.

## Dataset

EuroSAT contains 27,000 labeled Sentinel-2 image patches across 10 land-use and land-cover classes. TerraLens uses the 64×64 RGB release.

- Dataset: [EuroSAT on Zenodo](https://doi.org/10.5281/zenodo.7711810)
- Original repository: [phelber/EuroSAT](https://github.com/phelber/EuroSAT)
- Paper: [EuroSAT: A Novel Dataset and Deep Learning Benchmark](https://doi.org/10.1109/JSTARS.2019.2918242)

## Responsible AI and limitations

- EuroSAT supplies image-level labels, not segmentation masks or object boundaries.
- It does not contain systematic before-and-after pairs.
- The source imagery covers Europe; performance does not establish global generalization.
- Confidence is model uncertainty, not a guarantee of correctness.
- Compare Mode is a triage signal, not proof of deforestation, construction, flooding, or another event.

## Project structure

```text
app.py                     Flask API and web server
terralens/features.py      Deterministic image descriptors
terralens/service.py       Inference, evidence, and comparison logic
scripts/download_data.py   Verified official dataset download
scripts/train_model.py     Reproducible training pipeline
templates/index.html       Accessible product interface
static/                    Styling, browser logic, and demo evidence
tests/                     Feature and API tests
artifacts/                 Model artifact and model card
```

## License

Project code is released under the MIT License. EuroSAT imagery retains its source terms; see the official Zenodo record.
