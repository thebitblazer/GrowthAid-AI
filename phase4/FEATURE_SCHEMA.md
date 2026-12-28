# Phase 4 research feature schema

The file uses descriptive column names. Mapping to DHS variables is provisional. No survey release, extraction code, unit metadata or permission was authenticated. See [the inspection report](../DATASET_REPORT.md) for the source definitions and [preprocessing](../PREPROCESSING_REPORT.md) for missing values. The model accepts a pandas frame of **cleaned** variables. Passing raw values to fitted models will produce incorrect scores.

| Clean field | Source | Rule and units |
|---|---|---|
| age | child_age_months | Completed months, 0–59 |
| age_band | age | Integer division by 6, codes 0 through 9 |
| sex | child_sex | 1 male, 2 female, WHO reference convention |
| order | birth_order | Birth rank, 1–30 guard, observed 1–16 |
| first | order | 1 for first birth, otherwise 0 |
| interval | preceding_birth_interval_months | Months since previous birth, structural zero for first birth only |
| size | size_at_birth | Reported size 1 very large through 5 very small, nominal indicators |
| birth_g | birth_weight_grams | Grams, 500–6,000 |
| maternal_age | mother_age_years | Completed years at interview, 15–49 |
| education | mother_education | 0 none, 1 primary, 2 secondary, 3 higher |
| height_cm | mother_height_mm | Maternal height in cm after division by 10, 120–200 |
| bmi | mother_bmi_x100 | Maternal BMI in kg/m² after division by 100, 12–60 |
| residence | residence_type | 1 urban, 2 rural |
| water | drinking_water_source | Nominal source code. Observed usable codes 11, 12, 13, 14, 21, 31, 32, 41, 42, 43, 51, 61, 62, 71, 92, 96 |
| toilet | toilet_type | Nominal facility code. Observed usable codes 11, 12, 13, 14, 15, 21, 22, 23, 31, 41, 44, 96 |
| household | household_size | People, 1–95 guard, observed 1–35 |

The registration vector contains the 16 fields above from 14 source concepts. Neither state nor wealth is required. Maternal height and BMI need measurements or reliable records. The model was trained on survey-time values. Birth-time maternal measurements would change the meaning. Retain unknowns as NaN. For BMI, pregnancy, postpartum status and measurement technique cannot be verified. Water source is distinct from actual water safety. Confirm local codes before applying any mapping to a different dataset.

## Additional experiment fields

- The state experiment adds the state code as an unordered indicator. The wealth experiment separately adds 1–5 survey-relative wealth quintile. Neither is eligible for registration model selection.
- The portable transfer model uses age_band, sex, education, residence, order_band (1, 2–3, 4+), maternal_band (five-year groups starting at 15, with 40–49 combined), and wealth_band (1–2, 3, 4–5). Survey-relative wealth and educational levels may not have equivalent meanings across countries.
- The age/sex baseline uses only age_band and sex. The prevalence baseline is constant.
- psu, strata, sampling weight, allocation, all Z-scores and the three labels are excluded from every input vector. No current child measurement enters the models.

Each joblib contains the exact fitted feature order, fold-independent final training transformer, classifier, calibrator, threshold, outcome and input digest. Private schema.json records the observed domains and feature sets. Only load trusted local artifacts. Individual SHAP output is confidential.

## Reproduce from GrowthAid on Windows

Use Python 3.12.10 and the Phase 3 requirements-research.txt pins. Native XGBoost, LightGBM and CatBoost SHAP implementations require no separate SHAP package. The research directory is fixed. Use a fresh isolated checkout with an empty private/phase4 directory for each new run. Restore the exact authorized private CSV and the matching Phase 3 BDHS artifacts described in [the README](../README.md) for external validation. The user-supplied CSV is not distributed.

~~~powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-research.txt
& $py -m phase4.prepare
& $py -m phase4.train
& $py -m phase4.evaluate
& $py -m phase4.paired
& $py -m phase4.explain
& $py -m phase4.explain --row 0
& $py -m phase4.reports
& $py -m unittest discover -v
~~~

The row argument indexes the cleaned file from zero, independent of clinic IDs. Outputs are written under private/phase4. The reports command regenerates the three top-level Markdown reports. The full legacy test suite also requires the separate NFHS district CSV described in the README. Model selection is locked on completion and the training command refuses to replace an existing lock. Rerunning preparation or evaluation rewrites their derived files. Keep the same source, seed and installed library versions. Cross-machine bitwise identity is not guaranteed.
