# Phase 4 · preprocessing and leakage controls

[Source audit](DATASET_REPORT.md) · [Field definitions and reproduction](phase4/FEATURE_SCHEMA.md)

## Age and covariates

Of 232,920 source rows, 221,263 have an age in 0–59 completed months. The following counts apply after that restriction. No narrower complete-case filter was imposed. Special values follow the [DHS map](https://dhsprogram.com/pubs/pdf/DHSG4/Recode7_Map_31Aug2018_DHSG4.pdf) where the field matches. Numeric plausibility guards on maternal and birth measurements are explicit research decisions, distinct from official outcome flags.

| Field | Treatment | Missing afterwards |
|---|---|---:|
| Birth interval | 84,520 first births with no preceding interval receive structural zero plus first-birth flag. Keep later intervals ≥5 months only if preceding birth can fall after maternal age 10 allowing for completed years. 610 later births lack an interval and one fails chronology. Do not interpret 98 or 99 months as automatic missing codes. | 611 |
| Reported size | Retain 1–5. Treat 8 as unknown. | 2,880 |
| Birth weight | Exclude 17,119 not weighed (9996), 3,631 unknown (9998), and 137 other values outside 500–6,000 g. | 20,887 |
| Maternal height | 69 blanks, 3,632 absent (9994), 1,681 refused (9995), 161 other (9996), 266 additional values outside 120–200 cm after scaling. | 5,809 |
| Maternal BMI | 5,592 blanks and 261 flagged (9998). Divide by 100 and retain 12–60 kg/m². | 5,853 |
| Water | 97 is treated as unavailable household information consistent with the nonresident convention. Keep 96 as other. | 9,981 |
| Sanitation | Same treatment plus one blank. | 9,982 |

Other predictors pass the [schema](phase4/FEATURE_SCHEMA.md) guards. Maternal measurements are survey-time proxies. Pregnancy and the postpartum interval cannot be checked. No child measurement, Z-score, nutritional label or design identifier is in the registration predictor set.

## Outcome-specific targets

Use the [DHS nutritional status guide](https://dhsprogram.com/pubs/pdf/DHSG1/Guide_to_DHS_Statistics_DHS-7_v2.pdf) and [WHO standards](https://www.who.int/tools/child-growth-standards/standards). Keep inclusive plausibility endpoints and classify only values **strictly below −200** on the stored scale as positive. Values at −200 are negative. No label imputation.

| Target | Valid Z range | Blank | Height outside range 9996 | Age outside range 9997 | Flagged 9998 |
|---|---|---:|---:|---:|---:|
| Stunting | −6 to +6 | 10,174 | 0 | 19 | 5,045 |
| Wasting | −5 to +5 | 6,732 | 5,183 | 0 | 7,661 |
| Underweight | −6 to +5 | 9,579 | 0 | 19 | 1,141 |

| target | n | positive | fraction | excluded |
| --- | --- | --- | --- | --- |
| stunting | 206025 | 73072 | 0.3547 | 15238 |
| wasting | 201687 | 37553 | 0.1862 | 19576 |
| underweight | 210524 | 65043 | 0.3090 | 10739 |

198,802 rows have all three outcomes, 8,986 have two, 3,858 have one and 9,617 have none. The final group stays in the cleaned file for audit and contributes to no fit or evaluation.

## Sampling and isolation

Allocation is common across outcomes. Reserve codes 3, 12, 21 and 29 before fitting as an independent geography check. Shuffle remaining sorted PSU codes using NumPy seed 4701 and allocate 65% to fit, 15% to calibration and 20% to test by PSU count. Never split a PSU. Grouped cross-validation uses two shuffled folds only inside fit. The region and test outcomes play no role in choosing algorithms, calibrators or thresholds. Counts below describe the full age-eligible allocation and valid outcome rows separately.

| part | rows | PSUs | states | stunting | wasting | underweight |
| --- | --- | --- | --- | --- | --- | --- |
| cal | 28706 | 3826 | 32 | 26778 | 26231 | 27329 |
| fit | 126732 | 16578 | 32 | 117916 | 115386 | 120544 |
| region | 26739 | 4232 | 4 | 24980 | 24444 | 25480 |
| test | 39086 | 5102 | 32 | 36351 | 35626 | 37171 |

Each fit learns numeric medians, missing indicators for incomplete numeric columns and standardization from its training partition. Median interval includes structural zeros, with a separate first-birth flag and missing indicator. One-hot encoding treats observed missing categorical responses as a level and unseen values as all-zero. The population used to learn transformations never includes calibration or test rows. Sampling weights are divided by one million for secondary checks only. No survey-design inference or national prevalence estimate is claimed.

Clean data, observed category schema and complete frequencies reside under the Git-ignored private/phase4 directory. Source data remain unchanged.
