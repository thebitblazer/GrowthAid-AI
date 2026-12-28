"""Rebuild aggregate Markdown from the private, completed research run."""
import json
import pandas as pd
from .prepare import ROOT,OUT,RAW,DIGEST,hash_file,TARGETS
from .train import FAMILIES


def table(data,columns=None):
    if columns:
        data = data[columns.split()]
    def row(items):
        return "| "+" | ".join(str(x) for x in items)+" |"
    def field(x):
        if pd.isna(x):
            return "—"
        if isinstance(x,float):
            return str(int(x)) if x.is_integer() else f"{x:.4f}"
        return x
    return "\n".join([row(data.columns),row(["---"]*len(data.columns))]+[
        row(map(field,t)) for t in data.itertuples(index=False,name=None)])


def read(name):
    return pd.read_csv(OUT/(name+".csv"))


def save(name,text):
    (ROOT/(name+".md")).write_text(text.strip()+"\n",encoding="utf8")


def main():
    if hash_file(RAW)!=DIGEST:
        raise ValueError("Unknown source")
    audit = pd.read_csv(OUT/"audit.csv",dtype=str)
    lock = json.loads((OUT/"selection.json").read_text())
    save("DATASET_REPORT",f"""# Phase 4 · source inspection

**Unverified local extract.** The supplied name india_kr.csv suggests an Indian child recode. There is no original survey identifier, year, country code, extraction script, data dictionary, authorization notice or license in the CSV. Neither row count nor compatible coding authenticates it as NFHS. Analyses assume the descriptive headers and provisional mapping below. Confirm the source, permissions and representativeness with the data custodian before further use. No redistribution or deployment clearance is implied.

Read-only SHA-256 before and after processing: `{DIGEST}`. There are 232,920 rows and 22 numeric columns, all observed values integer-coded. Zero identical complete rows. Without household, mother and child identifiers, unique children and siblings cannot be verified. Missing ages and sampling mechanisms could create selection bias.

## Column audit

Raw quantiles include coded responses. Blank counts are parser missing values. Float64 reflects blank numeric cells. The modes column lists the three most frequent observed codes and counts where available. Complete per-value frequency tables stay in the private output directory.

{table(audit)}

## Interpretation and evidence

These are candidate equivalents in the [DHS VII recode manual](https://dhsprogram.com/pubs/pdf/DHSG4/Recode7_DHS_10Sep2018_DHSG4.pdf) and [DHS VII recode map](https://dhsprogram.com/pubs/pdf/DHSG4/Recode7_Map_31Aug2018_DHSG4.pdf). The specific survey's local extensions remain unknown.

- Child age corresponds to a completed-month field such as B19 or HW1. Child sex corresponds to B4. Birth order and preceding interval correspond to BORD and B11. B11 counts months between distinct births, so missing multiples cannot be resolved without additional fields. M18 is perceived birth size and M19 is weight at birth in grams.
- Mother age, education, height and BMI correspond to V012, V106, V438 and V445. The height unit is a millimetre, equivalent to one tenth of a centimetre. BMI uses two implied decimals.
- Wealth, residence, state, water, sanitation and household size resemble V190, V025, V024, V113, V116 and V136. Country-specific categories are kept nominal. State names are intentionally left unresolved. Wealth is relative within a survey. No direct income or illness markers are provided.
- Sampling fields resemble V021, V022 or V023, and V005. All 29,770 PSU codes are positive. No PSU spans more than one state, stratum, residence class or raw sampling weight. Thus the raw PSU key is consistent and unambiguous across the observed nesting fields. Reuse inside an identical nesting combination cannot be ruled out. Grouping all rows with the same PSU is conservative. There are 36 state codes and 2,709 strata.
- The three scores correspond to HW70 (height for age), HW71 (weight for age) and HW72 (weight for height), each multiplied by 100. Reference and measurement quality cannot be independently reconstructed without dates and original measurements.

## Quality considerations

The two most common birth weights are 3,000 and 2,500 g, suggesting heaping. Missing age occurs in 11,657 rows with no observed outcome scores. The sample contains no vaccination, recent illness, feeding or oedema variables. There is no validated future outcome or repeat-child linkage. The observations support cross-sectional status estimation only. See [cleaning decisions](PREPROCESSING_REPORT.md) and the [feature schema](phase4/FEATURE_SCHEMA.md).
""")
    d = pd.read_csv(OUT/"clean.csv",usecols=["part","state","psu",*TARGETS])
    split = d.groupby("part").agg(rows=("psu","size"),PSUs=("psu","nunique"),states=("state","nunique"),
                **{t:(t,"count") for t in TARGETS}).reset_index()
    summary = pd.DataFrame([dict(target=t,n=d[t].count(),positive=d[t].sum(),fraction=d[t].mean(),
                                excluded=d[t].isna().sum()) for t in TARGETS])
    save("PREPROCESSING_REPORT",f"""# Phase 4 · preprocessing and leakage controls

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

{table(summary)}

198,802 rows have all three outcomes, 8,986 have two, 3,858 have one and 9,617 have none. The final group stays in the cleaned file for audit and contributes to no fit or evaluation.

## Sampling and isolation

Allocation is common across outcomes. Reserve codes 3, 12, 21 and 29 before fitting as an independent geography check. Shuffle remaining sorted PSU codes using NumPy seed 4701 and allocate 65% to fit, 15% to calibration and 20% to test by PSU count. Never split a PSU. Grouped cross-validation uses two shuffled folds only inside fit. The region and test outcomes play no role in choosing algorithms, calibrators or thresholds. Counts below describe the full age-eligible allocation and valid outcome rows separately.

{table(split)}

Each fit learns numeric medians, missing indicators for incomplete numeric columns and standardization from its training partition. Median interval includes structural zeros, with a separate first-birth flag and missing indicator. One-hot encoding treats observed missing categorical responses as a level and unseen values as all-zero. The population used to learn transformations never includes calibration or test rows. Sampling weights are divided by one million for secondary checks only. No survey-design inference or national prevalence estimate is claimed.

Clean data, observed category schema and complete frequencies reside under the Git-ignored private/phase4 directory. Source data remain unchanged.
""")
    model_report(lock)


def model_report(lock):
    comparison = read("comparison")
    ci = read("intervals")
    sub = read("subgroups")
    imp = read("importance")
    selected = comparison.merge(ci,on=["part","target","model"])
    test = selected[selected.part=="test"]
    region = selected[selected.part=="region"]
    internal = comparison[comparison.part=="test"].copy()
    internal["cv_auc"] = [lock[r.target]["trials"].get(r.model,{}).get("auc") for r in internal.itertuples()]
    transfer = comparison[comparison.part=="BDHS"]
    geo = comparison[(comparison.part!="BDHS")&comparison.model.isin(["LightGBM","state","wealth"])]
    by_group = sub[(sub.part=="test")&(sub.group!="state")].copy()
    by_group["level"] = by_group.level.str.replace(r"\.0$","",regex=True)
    shap = imp.pivot(index="field",columns="target",values="mean_abs_log_odds").reset_index()
    save("PHASE4_MODEL_REPORT",f"""# GrowthAid AI · Phase 4 research results

**Keep the candidates offline.** The source is a user-supplied extract with unverified year, survey identity, unit metadata and permission. These are cross-sectional associations. No model estimates future nutritional outcomes or replaces measured WHO screening. No application components were changed.

[Dataset audit](DATASET_REPORT.md) · [Cohort and leakage controls](PREPROCESSING_REPORT.md) · [Feature schema and commands](phase4/FEATURE_SCHEMA.md)

## Locked registration candidates

Two-fold PSU-grouped development ROC-AUC chose the winner from the five registration algorithms per target. Test results did not change the choices. Intervals are 95% percentile intervals from 400 whole-PSU bootstrap draws with models and thresholds fixed. They describe held-out sampling variability only. They exclude development uncertainty and are not survey-design confidence intervals.

{table(test,"target model n events prevalence auc auc_lo auc_hi pr_auc pr_auc_lo pr_auc_hi ap")}

### Decisions at the frozen research thresholds

{table(test,"target threshold accuracy precision sensitivity specificity f1 tn fp fn tp")}

Sensitivity equals recall. TN, FP, FN and TP give the confusion matrix in row-major order with negative first. Maximizing calibration F1 favors recall and produces many false positives. **These cutoffs are unsuitable for clinical triage.** Wasting flags 14,174 false positives and misses 2,470 positive observations. Among 3,330 infants aged 0–5 months, wasting sensitivity is 94.7% and specificity only 6.4%. No clinical benefit or fairness has been demonstrated.

### Probability quality

{table(test,"target prevalence mean_prediction brier brier_lo brier_hi logloss ece")}

Brier and log loss are lower when predictions are better. ECE is the observation-weighted absolute gap between mean score and observed fraction within ten equal-width bins. A small pooled gap can conceal poor subgroup calibration. Wasting Brier is about 0.149 versus 0.152 for prevalence alone. The modest difference and low precision limit usefulness.

## Model comparison on identical outcome-specific test rows

AUC is area under the ROC curve. PR_AUC is trapezoidal area under the precision–recall curve. AP is stepwise average precision. The prevalence baseline uses the fitting fraction with threshold 0.5. Its constant score has no discrimination. For constant scores trapezoidal interpolation can inflate PR area, so compare AP to prevalence. The age/sex baseline fits logistic regression to six-month bands and sex. Research arms use LightGBM. State and wealth add one variable apiece to the registration features. Portable uses only harmonizable fields. Those three arms and both baselines were excluded from candidate selection.

{table(internal,"target model cv_auc auc pr_auc ap brier ece accuracy precision recall specificity f1")}

No repeated hyperparameter search. The fixed configurations were standardized logistic regression (C 0.5), 72 random forest trees (depth 14, minimum leaf 40), 140 XGBoost rounds (depth 4), 125 LightGBM rounds (15 leaves), and 160 CatBoost rounds (depth 6). Each supervised fit used inverse-frequency class balancing inside the training partition. The baseline constant was unweighted. Each fitted classifier received a separate sigmoid calibrator on natural class frequencies in held-out calibration PSUs. The calibration inputs are raw margins except for forest probability. Thresholds use maximum F1 on that same calibration set. All selections were written before either holdout was scored.

At startup Windows reported four cores, eight logical processors, about 7.65 GiB RAM and only about 0.8 GiB free. Training ran one model at a time with two CPU threads, float32 predictors and chunked data loading. Each fit stores a private pipeline with input digest and feature order. No hospital data were accessed by the research scripts.

## Geographic generalization and sampling sensitivity

Four state codes (3, 12, 21, 29) were entirely withheld. These are code-level checks with no assumption about place names. Higher AUC in a different population can reflect case mix. The larger ECE indicates less reliable absolute scores.

{table(region,"target model n events prevalence auc auc_lo auc_hi pr_auc ap brier mean_prediction ece sensitivity specificity")}

Matched LightGBM arms show how a state indicator improves some in-region rankings, especially wasting, yet fails to improve AUC on the four unseen codes. Unseen states map to all-zero state indicators. The registration candidates require neither state nor a survey-derived wealth quintile.

{table(geo,"part target model auc ap brier ece")}

Secondary weighted metrics using the supplied positive weights divided by one million follow. These are diagnostics only. Survey provenance, representativeness and the correct analysis weight remain unverified.

{table(read("weight_sensitivity"),"part target model prevalence auc ap brier ece sensitivity specificity")}

## Comparison with Phase 3 on the same 837 Bangladesh observations

The full registration models cannot be validated on the local BDHS 2022 extract because it lacks birth weight, maternal height, BMI and other required measurements. A separate portable LightGBM pipeline was trained entirely on the new source. Both it and the original Phase 3 models were evaluated on the exact original household holdout without local recalibration. Only the portable model treats these rows as an external population. This is a comparison of systems with different feature sets. The earlier study already inspected this holdout.

Portable inputs map HW1 to six-month bands, B4 to sex, BORD to birth rank groups, V013 to five-year maternal bands with 40+ combined, V106 to education, V190 to three relative wealth bands and V025 to residence. The existing Phase 3 pipelines use their original features and cutoffs. The same strict WHO labels are used for both. Country-relative measures may shift.

{table(transfer,"target model prevalence auc pr_auc ap brier mean_prediction ece sensitivity specificity")}

Paired differences are portable minus Phase 3. The intervals resample whole households 1,000 times. Lower Brier favors the portable model only when the difference is negative.

{table(read("paired"))}

All three paired ROC-AUC intervals include zero. Underweight AP increased in this sample, but the portable Brier point estimates are worse for all outcomes. The stunting Brier difference is particularly concerning. These exploratory results do not support switching the application to the new models. No comparison of different populations is used as evidence of improvement.

## Explainability

Native tree SHAP was computed for 2,048 fixed-seed held-out observations per selected model. The sigmoid calibration slope rescales raw-margin effects into calibrated log odds. The intercept is added to the base value. The implementation verifies that applying the sigmoid to the base plus the contributions reproduces the predicted probability within 0.000002. Encoded categories, missing indicators and derived age and birth-order fields are summed back to source concepts before taking mean absolute magnitude. These are model associations, not causes or treatment effects.

{table(shap)}

Maternal height has the largest mean absolute contribution for stunting and underweight. Child age and maternal BMI dominate wasting. Lower maternal height, BMI and birth weight tended to raise fitted log odds relative to the model baseline. Reported education, toilet categories and household size contribute differently by outcome. Household size has little direct contribution here. Correlated predictors may share predictive information. The table below reports average signed contributions among known responses in the lower and upper quartiles, including ties.

{table(imp[imp.low_mean.notna()],"target field q1 low_mean q3 high_mean")}

For sanitation the figures below are mean signed contributions by observed toilet code. The codes have not been authenticated against a country-specific dictionary.

{table(imp[imp.code31_mean.notna()],"target code31_mean code12_mean")}

## Subgroups on held-out PSUs

One global threshold per outcome. Age is in months, sex 1/2 corresponds provisionally to male/female, residence 1/2 to urban/rural and wealth runs from lowest to highest. Estimated performance differs by age and wealth. These descriptive strata do not establish model equity. The private subgroup CSV adds geographic holdout results and states with at least 100 observations.

{table(by_group,"target group level n prevalence auc ap brier ece sensitivity specificity")}

## Local outputs and limits

The Git-ignored private/phase4 directory holds 27 trained pipelines, cleaned data, the frozen selection manifest, per-column counts, schema, comparison.csv, intervals.csv, subgroups.csv, reliability.csv, weight_sensitivity.csv, paired.csv, importance.csv and confidential individual explanations. See the feature schema for exact commands. Tests check source integrity, age and target filtering, cluster separation, input leakage, threshold ties, hashes, saved predictions and SHAP reconstruction.

Before further use verify provenance and permission, obtain the exact country codebook and sample design, evaluate measurement availability and missingness during registration, and repeat validation in an independent local cohort. Recent illness, feeding, oedema and measurement technique cannot be checked in this source.
""")


if __name__=="__main__":
    main()
