> Historical NHANES validation. For the current application see [the BDHS report](MODEL_REPORT.md).

# GrowthAid AI • research and validation record

## Growth assessment

The [WHO Child Growth Standards](https://www.who.int/tools/child-growth-standards), [training course](https://www.who.int/publications/i/item/9789241595070), [WHO Anthro tools](https://www.who.int/tools/child-growth-standards/software) and the [official R implementation](https://github.com/WorldHealthOrganization/anthro) informed the independent Python engine. The five unmodified tables in reference/ come from the WHO anthro repository, data-raw/growthstandards, package version 1.1.0.9000, copyright World Health Organization, GPL-3. File digests are in reference/SHA256SUMS. The reference contains sex-specific daily and 0.1 cm LMS values. No external calls or approximate age bins are used for clinical records.

* Accept birth through 59 completed calendar months. Age for the tables is elapsed days. Before day 731 add 0.7 cm to standing measures. From day 731 subtract 0.7 cm from recumbent measures. BMI uses standardized stature in metres. WFL spans 45–110 cm and WFH 65–120 cm. Require cm to one decimal so no interpolation is necessary. Withhold unavailable indicators and never extrapolate. Entry bounds for kg and cm are broad software checks, not clinical thresholds.
* Z = ((x/M)^L − 1)/(LS). Beyond ±3 use the linear extension based on the distance between the same-side 2 and 3 SD values. LMS inverse supplies the chart references. Percentiles use the standard normal CDF and can round to 0 or 100. Classify before display rounding.
* Below −2 marks stunting for HAZ, underweight for WAZ and wasting for weight-for-stature or BMI-for-age. Below −3 marks severe deficit. For WHZ and BAZ, above +1 indicates possible risk, above +2 overweight, above +3 obesity. High WAZ alone cannot classify overweight. Values outside HAZ [−6,6], WAZ [−6,5] or WHZ/BAZ [−5,5] prompt immediate verification instead of ordinary interpretation. An extreme flag does not exclude serious illness.
* [WHO wasting and nutritional oedema guideline](https://www.who.int/publications/i/item/9789240082830) informs the urgent referral prompts. Bilateral pitting oedema suppresses weight-derived scores. This is not a complete acute malnutrition protocol. No MUAC, clinical stability or feeding assessment algorithm. Prematurity requires specialist review as age is chronological. No gestational adjustment. [NICE NG75](https://www.nice.org.uk/guidance/ng75/chapter/recommendations) describes early losses above 10% of birth weight and unusual loss after the first days. A local review prompt compares consecutive non-oedematous weights after day four, or a first-week loss through day four against an immediately prior birth-day record. This is a sensitive review prompt, not a validated faltering-growth classifier. No arbitrary slope forecast. Reminders depend on clinician-entered dates.
* Tests compare 16 scores across four examples in the [anthro README](https://github.com/WorldHealthOrganization/anthro#readme) within display precision, plus published WAZ and adjusted HAZ test cases, WFL median, posture transitions and exceptions. This checks implementation agreement, not clinical validation. The aid does not replace [WHO feeding guidance](https://www.who.int/news-room/fact-sheets/detail/infant-and-young-child-feeding) or an examination.

## Data and question

Can non-current-measurement factors distinguish **current WHZ above +2**, including obesity, in an examined US survey sample? This is a cross-sectional research exercise. It cannot estimate future malnutrition or substitute for direct screening. No linked longitudinal cohort was obtained. A DHS access page returned HTTP 403 and was not pursued. WHO standards describe distributions rather than linked family histories. [CDC NHANES](https://wwwn.cdc.gov/nchs/nhanes/continuousnhanes/default.aspx?BeginYear=2017) supplied accessible public-use examinations and questionnaires across six repeated cross-sections (2007–2018, E–J). The archive excludes row-level data. No attempt was made to identify participants.

The [UNICEF framework](https://www.unicef.org/documents/conceptual-framework-nutrition) supports considering diet, care and living conditions. Linked modules and selected fields follow the CDC codebooks.

| Source | Use |
|---|---|
| [DEMO](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/DEMO_J.htm) | DMDHHSIZ household size capped at 7. Exam months RIDAGEEX in E/F and RIDEXAGM later. RIAGENDR for scoring and subgroup checks. |
| [ECQ](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/ECQ_J.htm) | ECD010 maternal age at delivery bounded 14–45, ECD070A birth weight in whole pounds clipped to 3–11 for harmonization, ECQ020 maternal smoking during pregnancy. |
| [DBQ](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/DBQ_J.htm) | DBQ010 ever fed breast milk. Yes 1 and no 0 for both binary predictors. |
| [BMX](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/BMX_J.htm) | BMXWT and BMXRECUM below 24 months or BMXHT thereafter, used only for labels. |

No current anthropometry, sex, exam age or derived scores enter the five predictors. Environmental and service questions outside the fitted schema inform clinical history only. No income, race or direct parental identifiers are needed. Birth weight loses precision through grouping. Reported exposures may be misremembered. Survey month precision near the posture transition and unmeasured oedema can cause label error. The task is not calibrated to other countries, hospitals or demographic groups.

## Analysis and results

SEQN uniqueness checked before one-to-one joins and across cycles. Of 7,930 eligible examinations, 318 lacked a usable score and 32 exceeded the ±5 flag limit. The remaining 7,580 had 631 positives. See models/quality.txt for distributions and missingness. Invalid responses become missing. Fit median imputation and standardization inside each training fold. Exclude missing labels. Hold whole cycles together to reduce leakage from correlated records. Household identifiers are not explicitly linked. Unweighted sample metrics are not population estimates.

Train E–H (5,306), leave one cycle out for four-fold comparison. Tune two values per algorithm using average precision for the minority class. Retain natural frequencies for probability estimation. Logistic C 0.03 or 1, forest minimum leaf 25 or 75, gradient boosting depth 1 or 2. Random seed 42 where stochastic. Validate on I (1,242). Test J (1,032) held out of model and threshold decisions.

| Model | CV average precision | Validation AUROC | Validation AP | Validation Brier |
|---|---:|---:|---:|---:|
| Logistic C=1 | .1101 | .6063 | .1170 | .08084 |
| Forest, leaf 75 | .0984 | .6089 | .1202 | .08059 |
| Boost, depth 1 | .1021 | .5782 | .1113 | .08117 |

Retained logistic regression for research because it led cross-validation AP, was inexpensive and has exact signed standardized log-odds contributions. The forest had a slight validation edge. No candidate justified clinical use. The stored JSON contains preprocessing, coefficients, intercept and a validation-only Youden threshold of .07546. The threshold illustrates the tradeoff, not a clinical decision rule. No resampling or post-hoc recalibration. See models/comparison.csv for timings.

On J, ROC AUC .5769, PR average precision .1177, Brier .07098, mean estimate .0791 versus .0775 observed. Accuracy .4806, sensitivity .6000, specificity .4706, precision .0870, F1 .1519. TP 48, FP 504, TN 448, FN 32. Many false alarms and 40% of positives missed. Calibration in the aggregate does not establish reliable individual probabilities. Sensitivity was .653 for boys versus .516 for girls and .421 for households up to four people versus .762 for larger households. Sparse positives make these descriptive differences uncertain. These associations cannot establish causation or justify differential access. See models/test.csv and models/evaluation.png.

**Clinical inference is disabled.** The UI checks the artifact and missing fields, but never runs a patient probability or stores a prediction. The evaluation script uses the same JSON inference function as the isolated fictional demonstration. Positive contributions increase fitted log odds relative to training means, negative contributions decrease them. Never use them to assign blame or prioritize care. No other outcomes or prediction intervals were validated.

## Architecture and remaining risks

Flask, Waitress, server-rendered HTML, local SVG charts, ReportLab and SQLite keep this a single-machine application. No cloud inference, tracking, CDN, or network requirement after setup. Foreign keys, unique active visit dates, versioned profile changes, correction history, signed sessions, scrypt password hashes, CSRF checks, parameterized queries, throttling and role checks address common failure modes. The single clinic shares patient access among all staff. Administrators see aggregate counts only. Groups with an observed cell below five are suppressed as a whole. Repeated queries, overlapping periods and known clinic membership still create disclosure risks.

Before deployment require independent pediatric review, external and prospective validation with appropriate uncertainty and subgroup assessment, local data rights and consent, safeguarding and escalation protocols, legal and regulatory classification, penetration testing, monitored encrypted hosting, MFA, least-privilege assignment, protected audit trails, tested migrations and disaster recovery, usability and accessibility review, and operational governance. Local operators have database access. No regulatory approval or compliance claim. See [WHO AI ethics guidance](https://www.who.int/publications/i/item/9789240029200) and [TRIPOD+AI](https://www.tripod-statement.org/tripod-ai/) for governance and reporting context.
