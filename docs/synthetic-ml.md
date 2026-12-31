# Synthetic-data ML demo — not real crash risk / not for navigation decisions

This AI-assisted classroom experiment uses only the 1,500 generated rows in
`data/india/mumbai/raw/sample_accidents_mumbai.csv` (January 2022 through June 2024).
The 53 historical media reports remain separate. No traffic exposure is available.

## Reproduce from the repository root

Use the README Python 3.10 environment. For training, XGBoost requires OpenMP.
On this Apple Silicon machine the local runtime was installed with the following commands.
Skip this block on other platforms or if OpenMP is already available.

```bash
curl -fsSL https://conda.anaconda.org/conda-forge/osx-arm64/llvm-openmp-15.0.5-h7cfbb63_0.tar.bz2 -o .venv/omp.tar.bz2 &&
echo 'df8d545338b3a895d5d010aa1d672d484006b4f3f406ff5146b18f51f3acd0ea  .venv/omp.tar.bz2' | shasum -a 256 -c - &&
tar -xjf .venv/omp.tar.bz2 -C .venv lib/libomp.dylib
```

```bash
uv --no-cache pip install --python .venv/bin/python -r requirements-synthetic.txt
DYLD_LIBRARY_PATH="$PWD/.venv/lib" .venv/bin/python -m scripts.train_synthetic
npm run test:demo
npm start
```

Open http://127.0.0.1:5500/ and enable **Show simulated crash counts (classroom demo)** for Bandra West → Juhu Beach. Switch between car routes A, B and C.

## Method and evaluation

There are 131 H3 resolution 8 cells. At each cutoff, include only cells seen earlier.
Predict the number of generated records per whole cell in the next six months.
Features use only earlier months, counting from January 2022.

- prior_half_mean = six times cumulative count divided by elapsed months
- last_half and last_quarter = counts in the previous six and three months
- active_month_fraction = months with records divided by elapsed months

Zero means no generated rows in that window for a previously seen cell. It conveys no safety information.
Training cutoffs in July 2022, January 2023 and July 2023 yielded 77, 95 and 114 rows (286 total).
January–June 2024 was held out without refitting. The 124 known cells accounted for 283 of 291 events.
Eight events in seven new cells were outside coverage. This temporal test allows repeated cells.
There was no spatial holdout or test of generalization to new areas.

XGBoost 2.0.3 used count:poisson, poisson-nloglik, 45 histogram rounds, depth 2,
learning rate 0.06, minimum child weight 5, L2 penalty 3, seed 42 and one thread.

| Predictor | MAE | RMSE | Mean Poisson deviance |
|---|---:|---:|---:|
| XGBoost | 1.394 | 2.102 | 1.582 |
| prior_half_mean | 1.192 | 1.883 | 1.164 |

Lower is better. The baseline won on all three measures.

## Files and serving

Under `data/india/mumbai/`, preprocessing writes `processed/synthetic_events.parquet`
and `features/synthetic_half_years.parquet`. Under `models_store/mumbai_mmr/synthetic_demo/`,
training writes `model.json`, `metrics.json` with input hash, `holdout_predictions.parquet`
and `lookup.json` with frozen test predictions. The ZIP also includes features/synthetic_half_years.csv for Excel.

POST `/demo/synthetic-counts` with `{"vertices":[[19.06,72.83],[19.07,72.84]]}`.
The server samples the polyline at intervals up to 100 m and looks up distinct sampled cells.
Short crossings may be missed. Unknown cells return null. The displayed estimates cover
entire cells during the historical test period. They cannot quantify individual trips,
rank routes by safety or predict current conditions. The real risk model remains disabled.
