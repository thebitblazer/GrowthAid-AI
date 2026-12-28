# GrowthAid · BDHS22-v1

Fictional demonstration only. Wasting discrimination was near chance. Low scores missed many affected children. Never use these scores to reduce urgency or direct treatment.

## Independent household holdout

|Outcome|Selected model|CV AUC|Test AUC|Accuracy|Precision|Recall|F1|Brier|Log loss|TN / FP / FN / TP|
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
|Stunting|XGBoost depth 1|.667|.625|.676|.328|.420|.368|.169|.518|487 / 162 / 109 / 79|
|Wasting|Logistic C=.05|.555|.502|.665|.151|.339|.209|.114|.392|520 / 208 / 72 / 37|
|Underweight|XGBoost depth 1|.643|.630|.671|.328|.434|.374|.168|.516|480 / 168 / 107 / 82|

[All nine evaluations](models/bdhs.json) include input checksum, prevalence, tuned parameters and thresholds. Only load trusted local joblib files.

Seed 412. Disjoint households contributed 2,442 training, 808 calibration and 837 test records. Selection used mean four-fold stratified household-grouped ROC-AUC on training data. Each fold fitted modal imputation, one-hot encoding and balanced class weights internally. Logistic C was .05 or .5, forest leaf size 12 or 45 with 120 trees, and XGBoost depth 1 or 3 with 70 rounds at .06. Sigmoid calibration used separate unweighted data. The highest test AUC can differ from the CV winner. Differences may reflect sampling noise.

Bands use the 33rd and 67th calibration score percentiles for relative comparison across outcomes with different base rates. Classification metrics count the upper band as positive. Ties can change band sizes. These cutoffs have no clinical validation.

## Evidence and implementation

- Biswas S, Afrin MJ, Faroque O, Rohman ML, Islam MM and Shikdar S (2026), *Multilevel Determinants of Under-Five Child Undernutrition in Bangladesh*, Islamic University. [Repository and attribution](https://github.com/Omarrfaroqueiu79/child-undernutrition-bdhs2022). Local derived BDHS 2022 CSV, 4,087 distinct mother and child index pairs. MIT covers software and documentation. Raw DHS data require registration. Confirm data rights before further use or redistribution.
- The source R analysis and labels agree on HW70 for height-for-age, HW72 for weight-for-height and HW71 for weight-for-age. The local codebook reverses the last two. Training uses strictly below −2, excluding 8, 5 and 8 boundary positives respectively. No anthropometry, outcome flags, identifiers or district aggregates enter the predictors.
- Completed months map to five 12-month Child_Age bands and reference sex to Child_Sex. Survey fields map directly to Birth_Order, Mother_Age at survey, Mother_Education, Wealth_Index, Residence, Drinking_Water, Toilet_Facility, Electricity and Floor_Material. Birth weight, feeding and clinical history lack matching predictors. More than two unknown survey fields suppress scoring. This coverage guard is an engineering choice.
- [Ghana explainable ML study](https://github.com/jessicanigre-droid/Explainable-Machine-Learning-for-Childhood-Malnutrition-in-Ghana-DHS-2022-) informed independent model comparison and attribution. No notebook code or Ghana microdata used. For each calibrated classifier, 32 fixed-seed permutations approximate Shapley contributions against training modes. Probability-point differences sum to the score change before display truncation and rounding. Correlated responses and atypical combinations limit interpretation. Associations do not imply causes.
- [India NFHS-5](https://github.com/M1004G/Prediction-of-Malnutrition-in-Children-Under-Five-Years-of-Age-using-Machine-Learning), Ministry of Health and Family Welfare and IIPS, 2019–21. 706 district rows. Education covers women aged 15–49. Mother-specific measures are unavailable. Invalid cells display as unavailable.
- Internal unweighted evaluation only. Geographic clusters may overlap. No independent hospital, geographic, fairness, longitudinal or clinical utility validation.

## Monitoring and verification

[WHO growth standards](https://www.who.int/tools/child-growth-standards/standards) remain independent. Five bundled checksums matched. A decline of 0.5 SD or absolute move of 1 SD prompts exploratory trend review separately from WHO classifications. Three to five recent measurements yield a median 30-day change with minimum and maximum observed rates. Identical rates can collapse this range. Actual growth can fall outside it. Gaps outside 21–45 days, posture transition, age limits and unsuitable measurements suppress projections.

Before Phase 3, Windows CPython 3.12.10 passed 13 unittest cases and a Chromium test with fictional registration, consent, assessments, chart interaction, scoring, scheduling, PDF download and district comparison. Desktop and 390 px checks passed. Offline setup and pip dependency checks succeeded. SQLite backup integrity passed and original records matched after isolated testing.


## Phase 3 · comparison and decision

**Keep BDHS22-v1.** New classifiers did not demonstrate a reliable improvement. No patient data were used. The original 837-child household holdout has now been examined multiple times. It is independent of fitting but cannot provide fresh external validation. An Indian prospective validation cohort is needed before any clinical use.

|Outcome|Original AUC|Prevalence|Age and sex|Logistic|Forest|XGBoost|LightGBM|CatBoost|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Stunting|.6246|.5000|.5845|.6297|.6295|.6192|.6182|.6260|
|Wasting|.5019|.5000|.4951|.5126|.5269|.5146|.5228|.5099|
|Underweight|.6301|.5000|.5483|.6277|.6263|.6298|.6277|.6200|

Each cell shows test ROC-AUC after within-family tuning. Benchmark.py evaluated 90 configurations across three targets. Each family used two regularization or tree settings, a smaller predictor set with six-month age bands, and the full set with three- and six-month bands with and without balanced weights. Folds recomputed modes and encodings. Logistic recalibration on held-out log odds used the original calibration partition. The prevalence baseline predicts training prevalence with a 0.5 decision threshold. Other baselines and challengers use their upper calibration band. Test AUC did not choose the challenger.

|CV-selected challenger|Accuracy|Precision|Recall|F1|Brier|Log loss|TN / FP / FN / TP|95% paired AUC difference interval|
|---|---:|---:|---:|---:|---:|---:|---|---|
|Stunting · LightGBM|.6714|.3253|.4309|.3707|.16923|.5197|481 / 168 / 107 / 81|−.0294 to +.0161|
|Wasting · CatBoost|.6667|.1398|.3028|.1913|.11414|.3917|525 / 203 / 76 / 33|−.0315 to +.0532|
|Underweight · LightGBM|.6643|.3217|.4392|.3714|.16882|.5175|473 / 175 / 106 / 83|−.0146 to +.0105|

Intervals use 500 paired household bootstrap samples of test predictions. They exclude training and selection uncertainty. [Complete results](models/phase3.json). Wasting recall fell from .339 to .303. Even the best wasting test AUC was .527, and all five wasting challengers had higher Brier loss than constant prevalence (.11339). The 109 test positives and lack of recent illness, feeding, birth weight, maternal nutrition and longitudinal measurements limit what can be learned. Wealth is a proxy, not reported household income. Selected survey predictors have no missing values in this extract. Missingness at deployment remains unvalidated. With one or two missing answers the backend now scores all allowed combinations and reports sensitivity separately from modal imputation. It never assigns causal meaning to model contributions.

## Phase 3 · external sources and permissions

- [NFHS data access](https://www.nfhsiips.in/nfhsuser/datarequest.php) requires registration and a data request for individual files. The [CNNS report](https://www.unicef.org/india/sites/unicef.org.india/files/2020-02/CNNS-report.pdf) is public. A [CNNS research publication](https://repository.ias.ac.in/126126/1/PIIS2214109X21000772.pdf) describes request-based data access. No verified unrestricted individual extract was obtained. No accounts or applications were submitted.
- Downloaded 30 nonmissing India under-five annual prevalence observations, ten per outcome over 1989–2020, from World Bank WDI, UNICEF/WHO/World Bank Joint Malnutrition Estimates. [Stunting](https://data.worldbank.org/indicator/SH.STA.STNT.ZS?locations=IN), [wasting](https://data.worldbank.org/indicator/SH.STA.WAST.ZS?locations=IN), [underweight](https://data.worldbank.org/indicator/SH.STA.MALN.ZS?locations=IN). World Bank indicator terms CC BY 4.0. These are aggregate context only. Neither national nor district rates calibrate individual predictions.
- [SMOCC sample](https://github.com/cran/brokenstick/blob/master/man/smocc_200.Rd), Herngreen et al., Dutch 1988–89 cohort. CRAN brokenstick 2.7.0 (MIT), 1,942 rows, 200 children, 0–2.68 years, 36 missing heights. Removed ambiguous same-day records and excluded gestation under 37 weeks or unknown. Only birth weight is present.
- [Berkeley Child Guidance Study](https://github.com/cran/sitar/blob/master/man/berkeley.Rd), CRAN sitar 1.5.0 (GPL ≥2). 4,884 rows, 136 children aged 0–21 years. Used 1,491 under-five observations before quality filters, 218 missing heights and no missing weights. Gestational age unavailable. Historical cohort with no comparable monthly weight sequence.
- Package licenses describe the source distributions. Research extracts stay local. [Source URLs and checksums](models/validation_sources.json) pin the retrieved files. Only data files were read. No remote scripts ran.

## Phase 3 · growth backtests

Rolling origins used three to five prior visits, actual next visit timing and no observations from later dates as predictors. Ages converted using 365.25 days per year. Windows restart across gaps, the day-731 transition and observations beyond ±5 SD. Recorded height is used as age-appropriate stature because exact measurement posture is unavailable. Missing readings are excluded. Metrics below are MAE / RMSE in the indicated units. Multiple windows per child are correlated.

|Cohort and horizon|Children / windows|Last value|Previous median rate|Constant WHO Z|Research ridge|
|---|---:|---:|---:|---:|---:|
|SMOCC 21–45 days · cm|134 / 134|3.496 / 3.726|1.337 / 1.696|.943 / 1.242|.861 / 1.143|
|Berkeley 80–100 days · kg|136 / 807|.948 / 1.104|.665 / .839|.423 / .588|.377 / .514|
|Berkeley 80–100 days · cm|127 / 592|3.468 / 3.668|1.316 / 1.795|.815 / 1.093|.793 / 1.030|

[Detailed results](models/growth_validation.json) also include median pairwise slopes. Ridge learned a correction to constant-Z tracking using age, sex, horizon, last value, historical slope and expected value with five child-disjoint folds. It remains offline. Samples are small and historical, with no matched Indian validation or monthly weight evaluation. No future malnutrition classifier was trained.

The previous min–max velocity scenario covered 43.3%, 41.0% and 42.7% respectively. A separate exploratory split-conformal check used each child's first eligible window, randomly splitting children in half. At nominal 90%, constant-Z residual radii of 2.04 cm, 1.26 kg and 1.93 cm covered 92.5%, 85.3% and 92.1% on 67, 68 and 63 test children. These intervals are cohort-specific and withheld from patient reports. The application displays a second constant-Z scenario alongside the old range for suitable histories. Neither is a validated individual forecast.

## Phase 3 · safety and verification

All five tables matched fresh [WHO anthro sources](https://github.com/WorldHealthOrganization/anthro/tree/master/data-raw/growthstandards) byte for byte. Checked 13,366 rows at seven Z positions including extended tails, totaling 93,562 inverse reference checks plus percentile comparisons with SciPy. These mathematical checks complement the WHO published examples. Fixed floating-point drift at strict thresholds. Added tests for age, sex, invalid input, posture, prematurity, oedema and alert precedence. Prematurity requires specialist interpretation because corrected age cannot be derived from a binary flag.

A 25-point percentile shift or repeated decline totaling 0.5 SD over at least 42 days prompts review. These are exploratory flags. Clinician prompts consider WHO alerts before feeding, food access, water, sanitation and attendance barriers. See [WHO infant feeding](https://www.who.int/news-room/fact-sheets/detail/infant-and-young-child-feeding) and [WHO severe acute malnutrition identification](https://www.who.int/tools/elena/interventions/sam-identification). No care is assigned by score.

22 automated tests passed plus an isolated Chromium workflow with fictional records. SQLite integrity and foreign keys passed. Patient, visit, review, follow-up, user and audit tables matched the Phase 3 backup. No schema, template or workflow changes.
