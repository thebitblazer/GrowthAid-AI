# Reproducing the research

Run all commands from the project root, in a separate working copy.

## Restore optional research assets

The public checkout excludes all downloaded research repositories, raw data, clinical records, backups and serialized BDHS models. There are no submodules. The singular `reference/` directory contains the licensed WHO tables. The plural `references/` directory is local only. See [third-party terms](../THIRD_PARTY.md) before obtaining data. Never commit survey extracts or load joblib files from untrusted sources.

### District comparisons

Obtain permission to use the [NFHS-5 district extract](https://github.com/M1004G/Prediction-of-Malnutrition-in-Children-Under-Five-Years-of-Age-using-Machine-Learning) or request access via [IIPS](https://www.nfhsiips.in/nfhsuser/datarequest.php). Place the exact 706-row, 109-column file at `references/nfhs5-malnutrition/datafile.csv`. Its SHA-256 is `35cc2f6eed7a6ea346722a7f455081c780e17f14cd6cac4bca83982f0dc4db56`. District and state comparisons require this file. Individual NFHS microdata are incompatible with this adapter.

### Child-level estimates

1. Confirm that the proposed use is authorized through [DHS](https://dhsprogram.com/data/available-datasets.cfm) and obtain the matching 4,087-child analytical CSV from [the study authors](https://github.com/Omarrfaroqueiu79/child-undernutrition-bdhs2022). A raw DHS file has a different schema.
2. Place the file at `references/child-undernutrition/data/BDHS_2022_child_undernutrition_final.csv`. Compare its SHA-256 with the sha256 field in [the original evaluation](../models/bdhs.json) before training. On Windows use `Get-FileHash -Algorithm SHA256` followed by the file path.
3. Stop the server and run the commands below. Training regenerates `models/bdhs.joblib` locally and rewrites the tracked metrics file. Keep these outputs together. Pin the SHA-256 of the trusted local build in GROWTH_MODEL_SHA256 before starting the server. Verify the build process and its inputs independently. Loading a malicious joblib can execute code. Without it, the staff estimate is unavailable and WHO screening still works.

~~~powershell
.\.venv\Scripts\python.exe train_bdhs.py
$env:GROWTH_MODEL_SHA256 = (Get-FileHash models/bdhs.joblib -Algorithm SHA256).Hash
.\start.bat
~~~

The Ghana notebook inspired the methodology. It is never needed at runtime. Public growth backtests download separate extracts into `private/validation/` and check [pinned source hashes](../models/validation_sources.json). Upstream revisions may require a reviewed snapshot. No downloaded research script needs to be run.

### Phase 4 wasting card

In local or demo mode the staff profile and assessment preview can show a separate current-status wasting estimate. This requires the original trusted private/phase4/wasting/XGBoost.joblib matching the SHA-256 in wasting.py. No survey CSV, external service or runtime training is needed. Never substitute an untrusted joblib. See [the Phase 4 evaluation](../PHASE4_MODEL_REPORT.md) for the separate PSU-grouped test results and [feature definitions](../phase4/FEATURE_SCHEMA.md) for units. Source and permissions remain unverified.

Open Research estimates to load probabilities. Expand Contributing factors or Tree SHAP contributions to request individual explanations. After obtaining research consent, open Edit profile. Record exact birth rank (First also suffices), current maternal age in years, household count, education and residence. Age and sex come from the assessment and child profile. Keep age and order consistent with any recorded bands. Missing essential values or conflicts withhold the probability. The other two cards independently require seven BDHS responses.

Birth weight in grams, reported birth size, preceding interval, maternal height and BMI, and verified source and facility codes can refine the model input. Leave unknown values blank. The adapter never converts improved/unimproved status to raw codes or grouped ages to midpoints. It passes gaps as NaN to the frozen transformer. First births use the original structural zero interval. No child anthropometry enters this pipeline.

The saved encoder, classifier and calibrator are reused. Exact Tree SHAP contributions are grouped by input and scaled into calibrated log odds. The full sum plus baseline is checked against the prediction before showing up to three contributions per direction. These associations include missingness effects. Discrimination is limited, provenance unverified and clinical use unsupported. No alert, saved visit probability or PDF uses the Phase 4 result.

## Tests

For a fresh checkout without research assets run the following core checks from PowerShell.

~~~powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m unittest -v test_phase3.Reference test_app.Standards.test_who_published_examples test_app.Standards.test_posture test_app.Standards.test_bad_measures_and_dates test_app.Standards.test_flags test_app.Standards.test_model test_app.Clinic.test_auth test_app.Clinic.test_family test_app.Clinic.test_admin test_app.Clinic.test_nurse test_app.Clinic.test_flow
~~~

After restoring both CSVs, training the local bundle and rebuilding Phase 4 outputs per [the research schema](../phase4/FEATURE_SCHEMA.md), run `python -m unittest -v` with the virtual environment active. The full suite includes data-dependent tests. For optional browser testing, install Playwright and Chromium in a test environment. Run smoke.py only against a fresh isolated demo server with the original account order, a temporary GROWTH_HOME and DEMO_PASSWORD set to the fictional setup password. The test adds records and saves screenshots and a PDF. Clear the temporary variables afterwards.

## ML performance and clinical limits

Held-out results on 837 Bangladeshi survey children, split by household. The model estimates current status. Bands compare scores against the calibration cohort. They have no validated clinical thresholds.

| Outcome | Retained classifier | ROC-AUC | Recall | Brier score |
|---|---|---:|---:|---:|
| Stunting | XGBoost | 0.625 | 0.420 | 0.169 |
| Wasting | Logistic regression | 0.502 | 0.339 | 0.114 |
| Underweight | XGBoost | 0.630 | 0.434 | 0.168 |

**Wasting discrimination was near chance.** Low estimates miss affected children. Never use these scores to dismiss symptoms or delay review. Factor contributions are statistical associations. Neither the survey models nor the growth scenarios have been validated for an Indian hospital.

## Phase 3 backend validation

Restart an already running server to load the Python changes. Only BDHS stunting and underweight can be displayed for research in local and demo mode. On the original 837-child holdout from 4,087 BDHS records, stunting, wasting and underweight AUCs were .625, .502 and .630. Cross-validation-selected alternatives scored .618, .510 and .628. No reliable gain was established. The backend reports sensitivity to missing answers and adds clinician prompts from measurements and history.

All five WHO tables matched fresh upstream data, including 93,562 numerical reference checks. The 30-day constant-Z scenario supplements recent growth rates. Monthly length MAE fell from 1.337 to .943 cm in 134 Dutch children. Quarterly weight MAE fell from .665 to .423 kg in 136 Berkeley children. Quarterly results cannot validate monthly weight predictions. The experimental regression and interval estimates stay offline.

Indian NFHS-5 and CNNS individual files require access arrangements. The 706 NFHS districts and 30 national World Bank indicator observations stay separate from training. See [sources, licenses, backtests, classifier metrics and limitations](../MODEL_REPORT.md). See the release test report for current coverage.

Run optional research checks from GrowthAid with the server's virtual environment. These commands install research dependencies, compare classifiers and validate public growth data without retraining the served bundle. The first validation downloads missing public sources into private/validation. Changed checksums require source review.

~~~powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-research.txt
& $py benchmark.py
& $py validate_growth.py
& $py -m unittest -v
~~~

## Legacy NHANES experiment

The following archived experiment is independent of the staff estimates. Its historical validation notes refer to the earlier app version.

The legacy experiment includes a JSON model and WHO tables. Run the following from the project root in a separate Python 3.12 virtual environment for research only. Network and curl are needed for acquisition. The 24 public survey files and intermediate rows are intentionally excluded. Validate download terms and keep row-level data local. Run on a copy because the scripts replace the bundled evaluation outputs.

~~~text
python -m pip install -r requirements-research.txt
python acquire.py
python prepare.py
python train.py
python evaluate.py
python risk.py
~~~

The last command alone needs only Python and the bundled artifact. It demonstrates signed log-odds contributions for a fixed fictional example. See [research and validation](../RESEARCH_AND_VALIDATION.md), [results](../models/test.csv), [comparison](../models/comparison.csv) and [plots](../models/evaluation.png). Application source and bundled WHO anthro tables are provided under GPL-3.0 with the license in LICENSE.md. See [third-party notices](../THIRD_PARTY.md) for attribution and redistribution limits.
