# Final release review

**Scope** — Local hospital demonstration with fictional data, ages 0–59 months. No branch merge, publication, external delivery or clinical deployment. The pre-release application and Phase 4 work remain recoverable. See [cleanup](CLEANUP.md) and [operations](OPERATIONS.md).

## Coverage

| Need | Implementation and boundaries |
|---|---|
| Longitudinal records | Staff registration, validated assessments, growth charts, monthly history, revision chain, review notes and follow-ups |
| Screening and guidance | Deterministic WHO indicators, change alerts, structured feeding, maternal, illness and environmental history, age-specific education and PDFs |
| Families | Verified linking, mobile read-only history and summaries, revocation, preferences, shared instructions and reminders |
| Public health | Hospital summaries and follow-up completion, district and state comparisons, separate national survey results |
| Research | Optional explainable current-status estimates and illustrative WHO trajectories. Phase 4 XGBoost wasting card for consented local research only |
| Delivery | Local Waitress, PWA assets, health endpoint, migration and recovery instructions. Live TLS, hardware devices and public push delivery remain unverified |

## Evidence applied

**WHO screening.** Five [WHO anthro tables](https://github.com/WorldHealthOrganization/anthro/tree/master/data-raw/growthstandards) cover length/height for age, weight for age, BMI for age and weight for length or height. The [numerical validation](../MODEL_REPORT.md) covered 13,366 rows at seven Z values, including tails, plus percentile checks. The release preserves those calculations and tests published examples, threshold boundaries, posture, invalid measurements, oedema and prematurity. No corrected age is inferred from a preterm flag. Clinical interpretation takes priority.

**Education.** Recorded age, feeding, growth concerns, recent illness and household access guide prompts. Review with a qualified clinician. Sources include [WHO infant feeding guidance](https://www.who.int/news-room/fact-sheets/detail/infant-and-young-child-feeding) and [India's National Health Mission](https://nhm.gov.in/images/pdf/programmes/child-health/guidelines/Enhancing-optimal-IYCF-practices.pdf). These suggestions are educational and have no treatment doses.

**ML.** The 4,087-row BDHS analytical file requires authorized access. BDHS22-v1 uses age band, sex, birth order, maternal age and education, wealth, residence, drinking water, sanitation, electricity and flooring. Measurements, outcomes and newly collected history are excluded from predictors. At least seven of nine survey fields and explicit consent are required. Unknown inputs are flagged. For missing answers, training modes and sensitivity across possible answers affect estimates only. Patient records retain missing values. Signed permutation contributions describe associations relative to a reference profile. Bands are relative to the calibration sample.

| Outcome | Model | Household holdout AUC | Brier | Release decision |
|---|---|---:|---:|---|
| Stunting | XGBoost | .625 | .169 | Optional research |
| Underweight | XGBoost | .630 | .168 | Optional research |
| Wasting (BDHS) | Logistic | .502 | .114 | Probability withheld |

The 837-child holdout showed limited discrimination. The [Phase 4 study](../PHASE4_MODEL_REPORT.md) preserves 27 pipelines from an unverified 232,920-row Indian extract. Survey year, permission, source and mapping remain unresolved. Internal results across different populations cannot establish superiority. No reliable external advantage justifies switching. The local staff research panel now loads only the frozen wasting XGBoost pipeline. Its internal test ROC-AUC was 0.6021 (95% cluster bootstrap interval 0.5950 to 0.6102). This result is separate from the BDHS table. The clinical report, historical scores and alert engine exclude the Phase 4 estimate. Model scores never generate clinical alerts. The local BDHS bundle loads lazily after a digest and schema check. Production disables scoring.

**Growth.** Velocity, percentile shifts, weight loss, stalling and repeated declines are review prompts. A repeated drop requires three descending WAZ or HAZ observations over at least 42 days and at least 0.5 SD total decline. These heuristics have no validated triage sensitivity. Constant-Z scenarios require at least 3/4/5 measurements respectively for 30/60/90 days with recent intervals 21–45 days. Unsafe observations, age limits and posture transitions suppress scenarios. The 30-day recent-rate range is descriptive.

Historical child-disjoint results from [the growth study](../MODEL_REPORT.md) give MAE / RMSE per measurement unit.

| Data and interval | Children | Recent rate | WHO constant Z | Offline ridge |
|---|---:|---:|---:|---:|
| SMOCC length, 21–45 days, cm | 134 | 1.337 / 1.696 | .943 / 1.242 | .861 / 1.143 |
| Berkeley weight, 80–100 days, kg | 136 | .665 / .839 | .423 / .588 | .377 / .514 |
| Berkeley height, 80–100 days, cm | 127 | 1.316 / 1.795 | .815 / 1.093 | .793 / 1.030 |

These historical cohorts do not establish transfer to an Indian hospital, monthly weight accuracy or a 60-day forecast. No prediction intervals are displayed. [MAL-ED](https://clinepidb.org/ce/app/workspace/analyses/DS_5c41b87221/new/details) requires access arrangements. No new authorized longitudinal cohort was available. Ridge remains offline.

**Analytics.** The optional 706-district NFHS-5 extract requires separate permissions. State summaries are unweighted district medians. The [29 May 2026 government release](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2266600&lang=1&reg=3) provides the separate NFHS-6 national comparison. Severe wasting is a distinct indicator. Education measures describe surveyed women. Local monthly bars count distinct children per month. The follow-up view separates the last due plan per child from all due plans. Groups with cells below five children are suppressed. This does not guarantee protection against differencing. No clinic data enter survey models or official statistics.

## Release verification

- Python 3.12 on Windows with local test assets and the unverified Phase 4 artifacts retained privately. **40 tests passed** in 11.312 seconds with unittest discovery. Coverage includes prior WHO, research and clinic tests, guardian changes, invitation reuse, direct URL rejection, corrections, consent withdrawal, reminders, mock push, migration, recovery, security headers, production startup rejection, guidance and forecast gating.
- A separate clean export of the Git index passed the 14 core tests in 4.030 seconds without any private data or optional model bundle. This is a subset of the full suite.
- Chromium passed browser_release.py at **1366, 390 and 768 px**. A nurse registered a child, recorded five visits and requested correction. A doctor corrected the visit, assigned follow-up and generated a PDF. A caregiver checked charts, a family PDF and reminders. The nurse completed the assignment. Isolation, chart points, measurement display, analytics, cache contents and offline fallback were checked. The separate legacy smoke.py flow passed on a temporary seeded server.
- Windows setup.bat and start.bat passed against an isolated local store. The real demo.bat launcher was checked with all four logins and /healthz on loopback. Browser verification identified a restricted port and a missing dashboard height. Both were corrected. Screenshots are synthetic.
- Migration and backup round-trip compared all seven pre-existing tables on an isolated copy. Original clinic, BDHS bundle and Indian source CSV matched the pre-release hashes. pip check passed. No real messages were sent.
- Remaining review includes physical devices and assistive technology, live proxy and push configuration, dependency remediation, concurrency/load tests, privacy review and prospective clinical validation.

To repeat, restore optional assets per [research instructions](RESEARCH.md), including Phase 4 outputs for the full suite. Use a separate test environment with Playwright and its Chromium binary. The browser test starts a private ephemeral server and writes synthetic outputs under private/tmp.

~~~powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m unittest discover -v
& $py -m pip check
& $py browser_release.py
~~~

## UI and performance review after 59552a

A local Flask test client signed in as a doctor against an isolated SQLite clinic with 126 fictional children and 378 visits. The eligible profile had three visits, all nine BDHS responses and sufficient wasting inputs. Measurements include rendering, session handling and audit writes. Each warm result is the median of 15 sequential requests following the first call, in milliseconds. These timings exclude network and browser work and are not a concurrency benchmark.

| Request | Before | After |
|---|---:|---:|
| Consented profile, first request in fresh process | 4149.81 | 48.82 |
| Consented profile, warm | 34.30 | 8.71 |
| Profile without consent, warm | 10.21 | 11.11 |
| Dashboard, warm | 19.77 | 17.52 |
| Clinic analytics, warm | 13.93 | 10.83 |
| Staff PDF, warm | 39.26 | 27.31 |

The consented profile HTML fell from 17,465 to 12,429 bytes. A cProfile sample attributed 28 ms to the wasting card and 20 ms to BDHS review in a 53 ms profile handler. Profiling adds overhead. These calls now run on demand. First opening research took 2,502 ms including model imports. The median repeat took 8.35 ms. First requests for individual factor panels took 12–21 ms once models were warm. Saved assessments and PDFs still compute eligible BDHS probabilities, so they can also incur a cold model load.

Authorized results have a 120-second reuse window with up to 32 entries in process memory. Cache lookups use a session-specific digest of the record, revision, visit, outcome and model inputs. Permissions and consent are checked on every request. Expired entries are discarded on access. No private HTML is cached by the browser worker. Restart after replacing approved model artifacts.

Comparison with the prior commit matched BDHS results across ten combinations of complete or missing inputs and matched hospital aggregate groups across all three reporting periods. The suite now checks score-only parity, delayed explanation requests, stale records, production restrictions and withdrawal. No training or changes to WHO standards were required.
