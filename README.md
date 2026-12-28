# GrowthAid AI

A local pediatric growth-monitoring demonstration for children from birth through 59 completed months. Use fictional records only. The application has no independent clinical validation. It cannot diagnose malnutrition, determine treatment or safely triage patients.

![GrowthAid patient overview showing six fictional children and follow-up counts](docs/demo-dashboard.png)

## Features and architecture

- **Records and follow-up** — register children, search by name or ID, record monthly visits, correct measurements with an audit trail, review alerts and print PDF reports.
- **Deterministic WHO screening** — sex- and age-specific Z-scores, percentiles and growth charts. The application flags unusual changes and shows illustrative growth scenarios.
- **Optional research features** — consent-based current-status estimates with signed factor contributions, plus a separate comparison of 706 Indian survey districts. These features require [local research assets](#restore-optional-research-assets).
- **Access controls** — doctor, nurse, caregiver and administrator roles, local password hashing, session expiry and CSRF checks.

| Layer | Implementation |
|---|---|
| Browser | Jinja templates, local CSS and JavaScript, SVG charts |
| Application | Flask routes in app.py, Waitress on loopback, ReportLab PDFs in report.py |
| Persistence | SQLite via storage.py and schema.sql, locally generated signing key |
| Assessment | growth.py and WHO LMS tables, support.py for monitoring, explanations and follow-up prompts |
| Research | survey_model.py, train_bdhs.py and benchmark.py for child-level analysis, districts.py for separate aggregate data, validate_growth.py for backtests |

## Quick start

From the root of a fresh checkout, install 64-bit Python 3.12. On Windows x64 use PowerShell. The first install requires internet access. No research data or trained BDHS model is needed to try the core workflow.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe storage.py init
.\start.bat
~~~

Save the generated demo password printed on first initialization. Open [GrowthAid on localhost](http://127.0.0.1:5055). Stop with Ctrl+C. Run only `start.bat` on subsequent launches. For Linux or macOS use `python3.12 -m venv .venv`, then substitute `.venv/bin/python` for the Windows interpreter and run `.venv/bin/python app.py` to start.

### Optional offline Windows installation

The wheel cache is excluded from Git. To prepare an offline installation on a matching Windows x64 machine with internet access, run these commands from a fresh checkout. Transfer the resulting wheels folder alongside the project before running setup offline.

~~~powershell
py -3.12 -m pip download --only-binary=:all: --require-hashes -r windows.lock -d wheels
.\setup.bat
.\start.bat
~~~

| Username | Demonstration |
|---|---|
| doctor | Register, edit, assess, correct measurements, acknowledge concerns, schedule and close follow-ups, download PDF |
| nurse | Clinical workflow except correction of saved visits |
| family | Mira Ray's measurements and shared instructions only, plus any newly linked children |
| admin | Suppressed aggregate clinic statistics and optional district comparisons |

The four fictional accounts share the initial demo password. These credentials do not provide real separation between people. Assign different passwords before evaluating access controls with multiple users. To recover a forgotten password, run `.\.venv\Scripts\python.exe storage.py reset doctor` and enter a new password. Substitute the appropriate username. Setup preserves an existing database and does not reprint the password.

## Walkthrough

Sign in as doctor. Try **Needs review** and open a flagged visit. Enter a review note and acknowledge it. In Overview, register a fictional child born about a year ago, link family, and fill in optional history and household details. Record an assessment a month ago in kg and cm, select posture and oedema status, review the WHO results and save. Add today's visit and switch chart metrics. Hover over, focus or tap points. Schedule a check with instructions and download the PDF. Sign out and verify access as family. Reminders appear in the portal. There are no external messages.

Size is standardized for posture. HAZ means length/height for age, WAZ weight for age, BAZ BMI for age and WHZ weight for length or height. One active visit per day. Corrections preserve previous measurements. An earlier change can reopen the next review. Use the correct birth date and sex before recording the first visit. They lock thereafter. Shared instructions must be caregiver-appropriate. Use the latest record for the report. Inspect older visits in the history.

## Operations

The default private folder holds clinic.db and a generated signing key. Optional environment variables are listed in .env.example. Keep this folder private and outside source control. Never expose the loopback server to a network. No built-in encryption at rest. Use OS access controls and disk encryption. The host date drives age and reminders. Audit timestamps use UTC. A session expires after 25 minutes of inactivity. Sign-out invalidates the account's other sessions. After repeated failed logins allow five minutes.

~~~powershell
$py = ".\.venv\Scripts\python.exe"
& $py storage.py backup "private\new-backup.db"
& $py storage.py user secondfamily caregiver
~~~

Choose a new file in an existing protected backup directory. For recovery stop the app, preserve the current private folder, copy a verified backup into a **new** private folder as clinic.db, point GROWTH_HOME to that folder and restart. A new signing key is created unless overridden. Check records and audit history before resuming. Schema v1 initializes idempotently. Back up before any upgrade. Never downgrade a database. A trusted local operator can use `storage.py purge ID` with a numeric child ID and exact confirmation. This permanently cascades clinical data including reviews. Audit event identifiers, backups and exported PDFs remain. Manage retention, secure disposal and backup expiration separately. No automatic expiry.

## Restore optional research assets

The public checkout excludes all downloaded research repositories, raw data, clinical records, backups and serialized BDHS models. There are no submodules. The singular `reference/` directory contains the licensed WHO tables. The plural `references/` directory is local only. See [third-party terms](THIRD_PARTY.md) before obtaining data. Never commit survey extracts or load joblib files from untrusted sources.

### District comparisons

Obtain permission to use the [NFHS-5 district extract](https://github.com/M1004G/Prediction-of-Malnutrition-in-Children-Under-Five-Years-of-Age-using-Machine-Learning) or request access via [IIPS](https://www.nfhsiips.in/nfhsuser/datarequest.php). Place the exact 706-row, 109-column file at `references/nfhs5-malnutrition/datafile.csv`. Its SHA-256 is `35cc2f6eed7a6ea346722a7f455081c780e17f14cd6cac4bca83982f0dc4db56`. The Community page requires this file. Individual NFHS microdata are incompatible with this adapter.

### Child-level estimates

1. Confirm that the proposed use is authorized through [DHS](https://dhsprogram.com/data/available-datasets.cfm) and obtain the matching 4,087-child analytical CSV from [the study authors](https://github.com/Omarrfaroqueiu79/child-undernutrition-bdhs2022). A raw DHS file has a different schema.
2. Place the file at `references/child-undernutrition/data/BDHS_2022_child_undernutrition_final.csv`. Compare its SHA-256 with the sha256 field in [the original evaluation](models/bdhs.json) before training. On Windows use `Get-FileHash -Algorithm SHA256` followed by the file path.
3. Stop the server and run the commands below. Training regenerates `models/bdhs.joblib` locally and rewrites the tracked metrics file. Keep these outputs together. Restart the app to reload the bundle. Without it, the staff estimate is unavailable and WHO screening still works.

~~~powershell
.\.venv\Scripts\python.exe train_bdhs.py
.\start.bat
~~~

The Ghana notebook inspired the methodology. It is never needed at runtime. Public growth backtests download separate extracts into `private/validation/` and check [pinned source hashes](models/validation_sources.json). Upstream revisions may require a reviewed snapshot. No downloaded research script needs to be run.

## Tests

For a fresh checkout without research assets run the following core checks from PowerShell.

~~~powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m unittest -v test_phase3.Reference test_app.Standards.test_who_published_examples test_app.Standards.test_posture test_app.Standards.test_bad_measures_and_dates test_app.Standards.test_flags test_app.Standards.test_model test_app.Clinic.test_auth test_app.Clinic.test_family test_app.Clinic.test_admin test_app.Clinic.test_nurse test_app.Clinic.test_flow
~~~

After restoring both CSVs and training the local bundle, run `python -m unittest -v` with the virtual environment active. The full suite includes data-dependent tests. For optional browser testing, install Playwright and Chromium in a test environment. Run smoke.py only against a fresh isolated demo server with the original account order, a temporary GROWTH_HOME and DEMO_PASSWORD set to the fictional setup password. The test adds records and saves screenshots and a PDF. Clear the temporary variables afterwards.

## Staff demonstration

Existing accounts and visits are preserved. Sign in as doctor or nurse, register a fictional child or edit one, and confirm authorization before linking a new caregiver. Use the optional survey section to record guardian consent and seven or more of the nine fields. Save and add a measurement. Age band and sex come from the visit and profile. The estimate refreshes when the profile changes. Visit history retains saved estimates separately. Withdrawing consent hides these snapshots and stops scoring. Earlier records have no retrospective snapshot.

Try three monthly measurements away from the length to height transition. The clinician sees a 30-day scenario and observed rate range. Visit alerts and follow-ups are independent of survey scores. Staff and administrators can compare two districts under Community. The education measures describe women aged 15–49.

## ML performance and clinical limits

Held-out results on 837 Bangladeshi survey children, split by household. The model estimates current status. Bands compare scores against the calibration cohort. They have no validated clinical thresholds.

| Outcome | Retained classifier | ROC-AUC | Recall | Brier score |
|---|---|---:|---:|---:|
| Stunting | XGBoost | 0.625 | 0.420 | 0.169 |
| Wasting | Logistic regression | 0.502 | 0.339 | 0.114 |
| Underweight | XGBoost | 0.630 | 0.434 | 0.168 |

**Wasting discrimination was near chance.** Low estimates miss affected children. Never use these scores to dismiss symptoms or delay review. Factor contributions are statistical associations. Neither the survey models nor the growth scenarios have been validated for an Indian hospital.

## Phase 3 backend validation

Restart an already running server to load the Python changes. The existing survey classifiers remain active. On the original 837-child holdout from 4,087 BDHS records, stunting, wasting and underweight AUCs were .625, .502 and .630. Cross-validation-selected alternatives scored .618, .510 and .628. No reliable gain was established. The backend reports sensitivity to missing answers and adds clinician prompts from measurements and history.

All five WHO tables matched fresh upstream data, including 93,562 numerical reference checks. The 30-day constant-Z scenario supplements recent growth rates. Monthly length MAE fell from 1.337 to .943 cm in 134 Dutch children. Quarterly weight MAE fell from .665 to .423 kg in 136 Berkeley children. Quarterly results cannot validate monthly weight predictions. The experimental regression and interval estimates stay offline.

Indian NFHS-5 and CNNS individual files require access arrangements. The 706 NFHS districts and 30 national World Bank indicator observations stay separate from training. See [sources, licenses, backtests, classifier metrics and limitations](MODEL_REPORT.md). All 22 tests and the fictional Chromium flow passed. Patient records matched the backup.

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

The last command alone needs only Python and the bundled artifact. It demonstrates signed log-odds contributions for a fixed fictional example. See [research and validation](RESEARCH_AND_VALIDATION.md), [results](models/test.csv), [comparison](models/comparison.csv) and [plots](models/evaluation.png). Application source and bundled WHO anthro tables are provided under GPL-3.0 with the license in LICENSE.md. See [third-party notices](THIRD_PARTY.md) for attribution and redistribution limits.
