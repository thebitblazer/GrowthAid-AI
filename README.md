# GrowthAid AI

A local hospital demonstration for monitoring children from birth through **59 completed months**. Nurses record measurements, clinicians review WHO screening and plan follow-ups, and authorized caregivers see growth charts, shared instructions and reminders.

**Use fictional records only.** This prototype has no independent clinical validation. It cannot diagnose, triage or prescribe treatment.

![Doctor dashboard with fictional records](docs/demo-dashboard.png)

## Start the isolated demonstration

In PowerShell at the project root, run the first two commands only for a fresh checkout with Python 3.12 x64. Reuse a working virtual environment.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\demo.bat
~~~

Open [the local demonstration](http://127.0.0.1:5070/). Read the four randomly generated passwords in `private/demo/credentials.txt`. Sign in as **nurse**, **doctor**, **caregiver** or **admin**. Stop with Ctrl+C. Running the launcher again preserves the fictional database. Keep the credential sheet private.

For a previously initialized local clinic, back up first and use `.\start.bat` on port 5055. This opens a different store and applies schema v2. See [operations and recovery](docs/OPERATIONS.md) before upgrading.

## What to try

1. As nurse, register a fictional child, confirm an authorized caregiver link and record historical and current measurements. Check the posture, units and dates before saving.
2. As doctor, review alerts, inspect charts, resolve corrections, schedule a follow-up and download the clinical PDF.
3. As caregiver, open the inbox, view shared plans and download the family summary. See the [mobile dashboard](docs/family.png).
4. As admin, compare aggregate clinic results and survey indicators. Small clinic groups are suppressed.

The core workflow runs without external services or restricted survey data. The PWA provides a public offline notice. Accessing records requires a live connection.

## Evidence and limits

WHO measurements drive screening. Three to five suitable monthly visits enable illustrative growth scenarios for 30, 60 and 90 days. These scenarios do not predict future malnutrition.

Optional **BDHS22-v1** research estimates describe current status. Household-held-out ROC-AUC was 0.625 for stunting and 0.630 for underweight on 837 children. The BDHS wasting probability remains withheld (ROC-AUC 0.502). With consent, staff can view the separate Phase 4 XGBoost wasting estimate and Tree SHAP contributions in local and demo mode. Its test ROC-AUC was 0.6021 on 35,626 children from an unverified Indian extract. The populations differ. All research scoring is disabled in production.

## Guide

| Topic | Reference |
|---|---|
| Demonstration, roles, architecture, database and HTTP interface | [System guide](docs/SYSTEM.md) |
| Setup, migration, backups, security and deployment | [Operations](docs/OPERATIONS.md) · [Environment](.env.example) |
| Scope, clinical limits and actual test results | [Release report](docs/RELEASE.md) · [Cleanup](docs/CLEANUP.md) |
| Restore optional research assets and run tests | [Reproduction guide](docs/RESEARCH.md) |
| WHO, BDHS, historical growth benchmarks | [Phase 3 report](MODEL_REPORT.md) · [Legacy study](RESEARCH_AND_VALIDATION.md) |
| Indian research | [Data](DATASET_REPORT.md) · [Cleaning](PREPROCESSING_REPORT.md) · [Schema](phase4/FEATURE_SCHEMA.md) · [Evaluation](PHASE4_MODEL_REPORT.md) |

The release guide supersedes older descriptions of live inference and deployment. Research reports preserve results at the time of each experiment.

[GPL-3.0 license](LICENSE.md) · [Third-party sources and permissions](THIRD_PARTY.md). Restricted datasets, trained research bundles, credentials and clinical stores are excluded from Git.
