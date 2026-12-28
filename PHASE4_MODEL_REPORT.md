# GrowthAid AI · Phase 4 research results

**Keep the candidates offline.** The source is a user-supplied extract with unverified year, survey identity, unit metadata and permission. These are cross-sectional associations. No model estimates future nutritional outcomes or replaces measured WHO screening. No application components were changed.

[Dataset audit](DATASET_REPORT.md) · [Cohort and leakage controls](PREPROCESSING_REPORT.md) · [Feature schema and commands](phase4/FEATURE_SCHEMA.md)

## Locked registration candidates

Two-fold PSU-grouped development ROC-AUC chose the winner from the five registration algorithms per target. Test results did not change the choices. Intervals are 95% percentile intervals from 400 whole-PSU bootstrap draws with models and thresholds fixed. They describe held-out sampling variability only. They exclude development uncertainty and are not survey-design confidence intervals.

| target | model | n | events | prevalence | auc | auc_lo | auc_hi | pr_auc | pr_auc_lo | pr_auc_hi | ap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stunting | CatBoost | 36351 | 13083 | 0.3599 | 0.6775 | 0.6714 | 0.6836 | 0.5343 | 0.5233 | 0.5447 | 0.5343 |
| wasting | XGBoost | 35626 | 6657 | 0.1869 | 0.6021 | 0.5950 | 0.6102 | 0.2481 | 0.2405 | 0.2579 | 0.2483 |
| underweight | CatBoost | 37171 | 11659 | 0.3137 | 0.6732 | 0.6667 | 0.6794 | 0.4778 | 0.4677 | 0.4888 | 0.4779 |

### Decisions at the frozen research thresholds

| target | threshold | accuracy | precision | sensitivity | specificity | f1 | tn | fp | fn | tp |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stunting | 0.2874 | 0.5749 | 0.4474 | 0.7699 | 0.4653 | 0.5659 | 10827 | 12441 | 3011 | 10072 |
| wasting | 0.1809 | 0.5328 | 0.2280 | 0.6290 | 0.5107 | 0.3347 | 14795 | 14174 | 2470 | 4187 |
| underweight | 0.2734 | 0.5760 | 0.4033 | 0.7343 | 0.5036 | 0.5207 | 12848 | 12664 | 3098 | 8561 |

Sensitivity equals recall. TN, FP, FN and TP give the confusion matrix in row-major order with negative first. Maximizing calibration F1 favors recall and produces many false positives. **These cutoffs are unsuitable for clinical triage.** Wasting flags 14,174 false positives and misses 2,470 positive observations. Among 3,330 infants aged 0–5 months, wasting sensitivity is 94.7% and specificity only 6.4%. No clinical benefit or fairness has been demonstrated.

### Probability quality

| target | prevalence | mean_prediction | brier | brier_lo | brier_hi | logloss | ece |
| --- | --- | --- | --- | --- | --- | --- | --- |
| stunting | 0.3599 | 0.3576 | 0.2096 | 0.2073 | 0.2117 | 0.6075 | 0.0040 |
| wasting | 0.1869 | 0.1891 | 0.1490 | 0.1458 | 0.1523 | 0.4716 | 0.0024 |
| underweight | 0.3137 | 0.3164 | 0.1978 | 0.1955 | 0.2005 | 0.5810 | 0.0053 |

Brier and log loss are lower when predictions are better. ECE is the observation-weighted absolute gap between mean score and observed fraction within ten equal-width bins. A small pooled gap can conceal poor subgroup calibration. Wasting Brier is about 0.149 versus 0.152 for prevalence alone. The modest difference and low precision limit usefulness.

## Model comparison on identical outcome-specific test rows

AUC is area under the ROC curve. PR_AUC is trapezoidal area under the precision–recall curve. AP is stepwise average precision. The prevalence baseline uses the fitting fraction with threshold 0.5. Its constant score has no discrimination. For constant scores trapezoidal interpolation can inflate PR area, so compare AP to prevalence. The age/sex baseline fits logistic regression to six-month bands and sex. Research arms use LightGBM. State and wealth add one variable apiece to the registration features. Portable uses only harmonizable fields. Those three arms and both baselines were excluded from candidate selection.

| target | model | cv_auc | auc | pr_auc | ap | brier | ece | accuracy | precision | recall | specificity | f1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stunting | prevalence | — | 0.5000 | 0.6800 | 0.3599 | 0.2304 | 0.0015 | 0.6401 | 0 | 0 | 1 | 0 |
| stunting | Logistic | 0.6709 | 0.6729 | 0.5294 | 0.5294 | 0.2109 | 0.0112 | 0.5825 | 0.4517 | 0.7477 | 0.4896 | 0.5632 |
| stunting | Forest | 0.6730 | 0.6713 | 0.5274 | 0.5275 | 0.2111 | 0.0063 | 0.5871 | 0.4543 | 0.7331 | 0.5049 | 0.5610 |
| stunting | XGBoost | 0.6760 | 0.6763 | 0.5334 | 0.5334 | 0.2099 | 0.0043 | 0.5626 | 0.4405 | 0.7978 | 0.4303 | 0.5676 |
| stunting | LightGBM | 0.6757 | 0.6761 | 0.5331 | 0.5332 | 0.2099 | 0.0037 | 0.5618 | 0.4399 | 0.7964 | 0.4299 | 0.5668 |
| stunting | CatBoost | 0.6763 | 0.6775 | 0.5343 | 0.5343 | 0.2096 | 0.0040 | 0.5749 | 0.4474 | 0.7699 | 0.4653 | 0.5659 |
| stunting | age_sex | 0.5706 | 0.5714 | 0.4296 | 0.4098 | 0.2267 | 0.0050 | 0.4354 | 0.3804 | 0.9042 | 0.1718 | 0.5355 |
| stunting | state | 0.6772 | 0.6806 | 0.5370 | 0.5371 | 0.2089 | 0.0041 | 0.5775 | 0.4498 | 0.7784 | 0.4645 | 0.5701 |
| stunting | wealth | 0.6773 | 0.6777 | 0.5341 | 0.5342 | 0.2096 | 0.0055 | 0.5720 | 0.4460 | 0.7808 | 0.4546 | 0.5677 |
| stunting | portable | 0.6331 | 0.6300 | 0.4685 | 0.4684 | 0.2196 | 0.0053 | 0.4862 | 0.4002 | 0.8574 | 0.2775 | 0.5457 |
| wasting | prevalence | — | 0.5000 | 0.5934 | 0.1869 | 0.1520 | 0.0038 | 0.8131 | 0 | 0 | 1 | 0 |
| wasting | Logistic | 0.5952 | 0.5978 | 0.2447 | 0.2448 | 0.1492 | 0.0023 | 0.4305 | 0.2145 | 0.7693 | 0.3527 | 0.3355 |
| wasting | Forest | 0.5981 | 0.5999 | 0.2453 | 0.2454 | 0.1491 | 0.0025 | 0.5386 | 0.2287 | 0.6195 | 0.5200 | 0.3341 |
| wasting | XGBoost | 0.6000 | 0.6021 | 0.2481 | 0.2483 | 0.1490 | 0.0024 | 0.5328 | 0.2280 | 0.6290 | 0.5107 | 0.3347 |
| wasting | LightGBM | 0.5987 | 0.6013 | 0.2479 | 0.2480 | 0.1490 | 0.0022 | 0.4583 | 0.2190 | 0.7403 | 0.3935 | 0.3380 |
| wasting | CatBoost | 0.5996 | 0.6026 | 0.2485 | 0.2487 | 0.1489 | 0.0023 | 0.4039 | 0.2118 | 0.8046 | 0.3119 | 0.3353 |
| wasting | age_sex | 0.5563 | 0.5615 | 0.2481 | 0.2215 | 0.1508 | 0.0028 | 0.2897 | 0.1936 | 0.8852 | 0.1529 | 0.3178 |
| wasting | state | 0.6212 | 0.6216 | 0.2586 | 0.2588 | 0.1478 | 0.0020 | 0.5683 | 0.2416 | 0.6127 | 0.5581 | 0.3466 |
| wasting | wealth | 0.5988 | 0.6020 | 0.2486 | 0.2488 | 0.1489 | 0.0027 | 0.5600 | 0.2317 | 0.5849 | 0.5543 | 0.3319 |
| wasting | portable | 0.5697 | 0.5671 | 0.2281 | 0.2281 | 0.1506 | 0.0016 | 0.3658 | 0.2000 | 0.7977 | 0.2666 | 0.3198 |
| underweight | prevalence | — | 0.5000 | 0.6568 | 0.3137 | 0.2153 | 0.0034 | 0.6863 | 0 | 0 | 1 | 0 |
| underweight | Logistic | 0.6700 | 0.6678 | 0.4708 | 0.4709 | 0.1991 | 0.0089 | 0.5361 | 0.3841 | 0.7938 | 0.4183 | 0.5177 |
| underweight | Forest | 0.6712 | 0.6671 | 0.4700 | 0.4700 | 0.1991 | 0.0062 | 0.5728 | 0.4003 | 0.7268 | 0.5025 | 0.5163 |
| underweight | XGBoost | 0.6752 | 0.6734 | 0.4788 | 0.4788 | 0.1977 | 0.0056 | 0.5696 | 0.4000 | 0.7443 | 0.4897 | 0.5203 |
| underweight | LightGBM | 0.6756 | 0.6734 | 0.4783 | 0.4784 | 0.1977 | 0.0041 | 0.5428 | 0.3877 | 0.7902 | 0.4297 | 0.5202 |
| underweight | CatBoost | 0.6757 | 0.6732 | 0.4778 | 0.4779 | 0.1978 | 0.0053 | 0.5760 | 0.4033 | 0.7343 | 0.5036 | 0.5207 |
| underweight | age_sex | 0.5414 | 0.5423 | 0.3581 | 0.3389 | 0.2143 | 0.0001 | 0.3383 | 0.3173 | 0.9635 | 0.0525 | 0.4774 |
| underweight | state | 0.6833 | 0.6824 | 0.4871 | 0.4872 | 0.1960 | 0.0034 | 0.5612 | 0.3981 | 0.7794 | 0.4615 | 0.5270 |
| underweight | wealth | 0.6768 | 0.6744 | 0.4798 | 0.4799 | 0.1975 | 0.0036 | 0.5827 | 0.4068 | 0.7209 | 0.5196 | 0.5201 |
| underweight | portable | 0.6144 | 0.6102 | 0.3990 | 0.3992 | 0.2085 | 0.0054 | 0.4373 | 0.3423 | 0.8617 | 0.2434 | 0.4900 |

No repeated hyperparameter search. The fixed configurations were standardized logistic regression (C 0.5), 72 random forest trees (depth 14, minimum leaf 40), 140 XGBoost rounds (depth 4), 125 LightGBM rounds (15 leaves), and 160 CatBoost rounds (depth 6). Each supervised fit used inverse-frequency class balancing inside the training partition. The baseline constant was unweighted. Each fitted classifier received a separate sigmoid calibrator on natural class frequencies in held-out calibration PSUs. The calibration inputs are raw margins except for forest probability. Thresholds use maximum F1 on that same calibration set. All selections were written before either holdout was scored.

At startup Windows reported four cores, eight logical processors, about 7.65 GiB RAM and only about 0.8 GiB free. Training ran one model at a time with two CPU threads, float32 predictors and chunked data loading. Each fit stores a private pipeline with input digest and feature order. No hospital data were accessed by the research scripts.

## Geographic generalization and sampling sensitivity

Four state codes (3, 12, 21, 29) were entirely withheld. These are code-level checks with no assumption about place names. Higher AUC in a different population can reflect case mix. The larger ECE indicates less reliable absolute scores.

| target | model | n | events | prevalence | auc | auc_lo | auc_hi | pr_auc | ap | brier | mean_prediction | ece | sensitivity | specificity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stunting | CatBoost | 24980 | 7851 | 0.3143 | 0.6887 | 0.6810 | 0.6965 | 0.5065 | 0.5065 | 0.1947 | 0.3358 | 0.0230 | 0.7435 | 0.5164 |
| wasting | XGBoost | 24444 | 3978 | 0.1627 | 0.6185 | 0.6087 | 0.6278 | 0.2408 | 0.2411 | 0.1331 | 0.1822 | 0.0201 | 0.6041 | 0.5592 |
| underweight | CatBoost | 25480 | 6595 | 0.2588 | 0.7146 | 0.7075 | 0.7224 | 0.4760 | 0.4760 | 0.1707 | 0.2942 | 0.0399 | 0.7246 | 0.5791 |

Matched LightGBM arms show how a state indicator improves some in-region rankings, especially wasting, yet fails to improve AUC on the four unseen codes. Unseen states map to all-zero state indicators. The registration candidates require neither state nor a survey-derived wealth quintile.

| part | target | model | auc | ap | brier | ece |
| --- | --- | --- | --- | --- | --- | --- |
| test | stunting | LightGBM | 0.6761 | 0.5332 | 0.2099 | 0.0037 |
| test | stunting | state | 0.6806 | 0.5371 | 0.2089 | 0.0041 |
| test | stunting | wealth | 0.6777 | 0.5342 | 0.2096 | 0.0055 |
| test | wasting | LightGBM | 0.6013 | 0.2480 | 0.1490 | 0.0022 |
| test | wasting | state | 0.6216 | 0.2588 | 0.1478 | 0.0020 |
| test | wasting | wealth | 0.6020 | 0.2488 | 0.1489 | 0.0027 |
| test | underweight | LightGBM | 0.6734 | 0.4784 | 0.1977 | 0.0041 |
| test | underweight | state | 0.6824 | 0.4872 | 0.1960 | 0.0034 |
| test | underweight | wealth | 0.6744 | 0.4799 | 0.1975 | 0.0036 |
| region | stunting | LightGBM | 0.6869 | 0.5018 | 0.1953 | 0.0233 |
| region | stunting | state | 0.6868 | 0.5034 | 0.1952 | 0.0212 |
| region | stunting | wealth | 0.6892 | 0.5039 | 0.1948 | 0.0215 |
| region | wasting | LightGBM | 0.6182 | 0.2408 | 0.1331 | 0.0206 |
| region | wasting | state | 0.6160 | 0.2393 | 0.1331 | 0.0149 |
| region | wasting | wealth | 0.6214 | 0.2434 | 0.1329 | 0.0193 |
| region | underweight | LightGBM | 0.7136 | 0.4734 | 0.1710 | 0.0382 |
| region | underweight | state | 0.7106 | 0.4701 | 0.1715 | 0.0379 |
| region | underweight | wealth | 0.7142 | 0.4733 | 0.1708 | 0.0366 |

Secondary weighted metrics using the supplied positive weights divided by one million follow. These are diagnostics only. Survey provenance, representativeness and the correct analysis weight remain unverified.

| part | target | model | prevalence | auc | ap | brier | ece | sensitivity | specificity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| test | stunting | CatBoost | 0.3582 | 0.6872 | 0.5440 | 0.2069 | 0.0053 | 0.7803 | 0.4661 |
| test | wasting | XGBoost | 0.1906 | 0.6011 | 0.2505 | 0.1512 | 0.0042 | 0.6361 | 0.4984 |
| test | underweight | CatBoost | 0.3224 | 0.6797 | 0.4912 | 0.1994 | 0.0050 | 0.7504 | 0.4957 |
| region | stunting | CatBoost | 0.3175 | 0.7002 | 0.5185 | 0.1934 | 0.0191 | 0.7434 | 0.5390 |
| region | wasting | XGBoost | 0.1722 | 0.6258 | 0.2597 | 0.1384 | 0.0147 | 0.6267 | 0.5531 |
| region | underweight | CatBoost | 0.2863 | 0.7184 | 0.5054 | 0.1794 | 0.0211 | 0.7260 | 0.5871 |

## Comparison with Phase 3 on the same 837 Bangladesh observations

The full registration models cannot be validated on the local BDHS 2022 extract because it lacks birth weight, maternal height, BMI and other required measurements. A separate portable LightGBM pipeline was trained entirely on the new source. Both it and the original Phase 3 models were evaluated on the exact original household holdout without local recalibration. Only the portable model treats these rows as an external population. This is a comparison of systems with different feature sets. The earlier study already inspected this holdout.

Portable inputs map HW1 to six-month bands, B4 to sex, BORD to birth rank groups, V013 to five-year maternal bands with 40+ combined, V106 to education, V190 to three relative wealth bands and V025 to residence. The existing Phase 3 pipelines use their original features and cutoffs. The same strict WHO labels are used for both. Country-relative measures may shift.

| target | model | prevalence | auc | pr_auc | ap | brier | mean_prediction | ece | sensitivity | specificity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stunting | phase3 | 0.2246 | 0.6246 | 0.3288 | 0.3224 | 0.1687 | 0.2379 | 0.0135 | 0.4202 | 0.7504 |
| stunting | portable | 0.2246 | 0.6396 | 0.3424 | 0.3463 | 0.1769 | 0.3267 | 0.1021 | 0.8085 | 0.3328 |
| wasting | phase3 | 0.1302 | 0.5019 | 0.1448 | 0.1503 | 0.1141 | 0.1004 | 0.0298 | 0.3394 | 0.7143 |
| wasting | portable | 0.1302 | 0.5135 | 0.1317 | 0.1342 | 0.1175 | 0.1839 | 0.0537 | 0.6881 | 0.2967 |
| underweight | phase3 | 0.2258 | 0.6301 | 0.3304 | 0.3232 | 0.1683 | 0.2014 | 0.0245 | 0.4339 | 0.7407 |
| underweight | portable | 0.2258 | 0.6546 | 0.3691 | 0.3719 | 0.1690 | 0.2871 | 0.0613 | 0.8466 | 0.3086 |

Paired differences are portable minus Phase 3. The intervals resample whole households 1,000 times. Lower Brier favors the portable model only when the difference is negative.

| target | metric | difference | lo | hi |
| --- | --- | --- | --- | --- |
| stunting | auc | 0.0151 | -0.0061 | 0.0361 |
| stunting | ap | 0.0239 | -0.0040 | 0.0587 |
| stunting | brier | 0.0082 | 0.0019 | 0.0138 |
| wasting | auc | 0.0115 | -0.0781 | 0.0965 |
| wasting | ap | -0.0161 | -0.0746 | 0.0247 |
| wasting | brier | 0.0034 | -0.0013 | 0.0079 |
| underweight | auc | 0.0245 | -0.0015 | 0.0509 |
| underweight | ap | 0.0488 | 0.0152 | 0.0858 |
| underweight | brier | 0.0008 | -0.0052 | 0.0065 |

All three paired ROC-AUC intervals include zero. Underweight AP increased in this sample, but the portable Brier point estimates are worse for all outcomes. The stunting Brier difference is particularly concerning. These exploratory results do not support switching the application to the new models. No comparison of different populations is used as evidence of improvement.

## Explainability

Native tree SHAP was computed for 2,048 fixed-seed held-out observations per selected model. The sigmoid calibration slope rescales raw-margin effects into calibrated log odds. The intercept is added to the base value. The implementation verifies that applying the sigmoid to the base plus the contributions reproduces the predicted probability within 0.000002. Encoded categories, missing indicators and derived age and birth-order fields are summed back to source concepts before taking mean absolute magnitude. These are model associations, not causes or treatment effects.

| field | stunting | underweight | wasting |
| --- | --- | --- | --- |
| age | 0.2326 | 0.1293 | 0.1597 |
| birth_g | 0.1405 | 0.2185 | 0.1119 |
| bmi | 0.1510 | 0.2268 | 0.1492 |
| education | 0.1122 | 0.1208 | 0.0477 |
| height_cm | 0.3006 | 0.2448 | 0.0523 |
| household | 0.0043 | 0.0041 | 0.0161 |
| interval | 0.0464 | 0.0321 | 0.0175 |
| maternal_age | 0.0354 | 0.0093 | 0.0266 |
| order | 0.1074 | 0.0731 | 0.0021 |
| residence | 0.0286 | 0.0019 | 0.0128 |
| sex | 0.0556 | 0.0850 | 0.0594 |
| size | 0.0058 | 0.0092 | 0.0122 |
| toilet | 0.0609 | 0.0818 | 0.0372 |
| water | 0.0092 | 0.0249 | 0.0295 |

Maternal height has the largest mean absolute contribution for stunting and underweight. Child age and maternal BMI dominate wasting. Lower maternal height, BMI and birth weight tended to raise fitted log odds relative to the model baseline. Reported education, toilet categories and household size contribute differently by outcome. Household size has little direct contribution here. Correlated predictors may share predictive information. The table below reports average signed contributions among known responses in the lower and upper quartiles, including ties.

| target | field | q1 | low_mean | q3 | high_mean |
| --- | --- | --- | --- | --- | --- |
| stunting | height_cm | 147.9000 | 0.5048 | 155.3000 | -0.4511 |
| stunting | bmi | 18.9600 | 0.2354 | 23.5775 | -0.2217 |
| stunting | birth_g | 2500 | 0.1668 | 3000 | -0.1694 |
| stunting | education | 1 | 0.1524 | 2 | -0.0893 |
| stunting | household | 5 | -0.0019 | 8 | 0.0040 |
| wasting | bmi | 18.9600 | 0.2003 | 23.7400 | -0.3269 |
| wasting | birth_g | 2500 | 0.1379 | 3000 | -0.1308 |
| wasting | height_cm | 148.3000 | 0.0353 | 155.6000 | -0.0925 |
| wasting | education | 1 | 0.0588 | 2 | -0.0341 |
| wasting | household | 5 | 0.0148 | 7 | -0.0219 |
| underweight | height_cm | 147.7000 | 0.3859 | 155.4000 | -0.3790 |
| underweight | bmi | 18.9650 | 0.3812 | 23.5050 | -0.3879 |
| underweight | birth_g | 2500 | 0.2767 | 3000 | -0.2748 |
| underweight | education | 1 | 0.1566 | 2 | -0.1012 |
| underweight | household | 5 | -0.0006 | 7 | 0.0000 |

For sanitation the figures below are mean signed contributions by observed toilet code. The codes have not been authenticated against a country-specific dictionary.

| target | code31_mean | code12_mean |
| --- | --- | --- |
| stunting | 0.1400 | -0.0609 |
| wasting | 0.0721 | -0.0428 |
| underweight | 0.1751 | -0.0851 |

## Subgroups on held-out PSUs

One global threshold per outcome. Age is in months, sex 1/2 corresponds provisionally to male/female, residence 1/2 to urban/rural and wealth runs from lowest to highest. Estimated performance differs by age and wealth. These descriptive strata do not establish model equity. The private subgroup CSV adds geographic holdout results and states with at least 100 observations.

| target | group | level | n | prevalence | auc | ap | brier | ece | sensitivity | specificity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stunting | age | 0-5 | 3559 | 0.2461 | 0.6056 | 0.3341 | 0.1805 | 0.0064 | 0.3368 | 0.7984 |
| stunting | age | 12-23 | 7188 | 0.4075 | 0.6599 | 0.5571 | 0.2237 | 0.0227 | 0.8453 | 0.3304 |
| stunting | age | 24-35 | 7272 | 0.3782 | 0.6712 | 0.5434 | 0.2152 | 0.0108 | 0.8276 | 0.3821 |
| stunting | age | 36-47 | 7195 | 0.3969 | 0.6857 | 0.5862 | 0.2148 | 0.0076 | 0.8550 | 0.3466 |
| stunting | age | 48-59 | 7625 | 0.3637 | 0.6696 | 0.5192 | 0.2128 | 0.0054 | 0.8024 | 0.4122 |
| stunting | age | 6-11 | 3512 | 0.2560 | 0.6278 | 0.3976 | 0.1814 | 0.0145 | 0.3982 | 0.7830 |
| stunting | sex | 1 | 18947 | 0.3720 | 0.6727 | 0.5414 | 0.2135 | 0.0065 | 0.7893 | 0.4309 |
| stunting | sex | 2 | 17404 | 0.3467 | 0.6815 | 0.5259 | 0.2054 | 0.0075 | 0.7471 | 0.5013 |
| stunting | residence | 1 | 7425 | 0.3036 | 0.6760 | 0.4806 | 0.1933 | 0.0102 | 0.6127 | 0.6459 |
| stunting | residence | 2 | 28926 | 0.3744 | 0.6736 | 0.5441 | 0.2138 | 0.0033 | 0.8026 | 0.4137 |
| stunting | wealth | 1 | 9883 | 0.4504 | 0.6564 | 0.6002 | 0.2293 | 0.0144 | 0.9002 | 0.2474 |
| stunting | wealth | 2 | 8643 | 0.3944 | 0.6540 | 0.5422 | 0.2225 | 0.0156 | 0.8219 | 0.3491 |
| stunting | wealth | 3 | 6945 | 0.3364 | 0.6512 | 0.4885 | 0.2084 | 0.0089 | 0.7175 | 0.4765 |
| stunting | wealth | 4 | 6037 | 0.2833 | 0.6653 | 0.4291 | 0.1893 | 0.0163 | 0.6187 | 0.6228 |
| stunting | wealth | 5 | 4843 | 0.2430 | 0.6438 | 0.3837 | 0.1736 | 0.0159 | 0.4494 | 0.7542 |
| wasting | age | 0-5 | 3330 | 0.2646 | 0.5449 | 0.2900 | 0.1943 | 0.0196 | 0.9467 | 0.0641 |
| wasting | age | 12-23 | 7132 | 0.1910 | 0.5970 | 0.2512 | 0.1518 | 0.0117 | 0.7247 | 0.3868 |
| wasting | age | 24-35 | 7149 | 0.1849 | 0.5829 | 0.2337 | 0.1487 | 0.0052 | 0.6233 | 0.4814 |
| wasting | age | 36-47 | 7050 | 0.1567 | 0.5946 | 0.2118 | 0.1301 | 0.0066 | 0.3937 | 0.7268 |
| wasting | age | 48-59 | 7487 | 0.1607 | 0.5926 | 0.2111 | 0.1329 | 0.0032 | 0.3932 | 0.7299 |
| wasting | age | 6-11 | 3478 | 0.2254 | 0.5708 | 0.2759 | 0.1731 | 0.0096 | 0.8087 | 0.2572 |
| wasting | sex | 1 | 18518 | 0.1963 | 0.6006 | 0.2572 | 0.1547 | 0.0036 | 0.6796 | 0.4580 |
| wasting | sex | 2 | 17108 | 0.1766 | 0.6000 | 0.2369 | 0.1427 | 0.0048 | 0.5680 | 0.5664 |
| wasting | residence | 1 | 7257 | 0.1840 | 0.5917 | 0.2363 | 0.1479 | 0.0128 | 0.5296 | 0.5885 |
| wasting | residence | 2 | 28369 | 0.1876 | 0.6058 | 0.2515 | 0.1492 | 0.0049 | 0.6539 | 0.4907 |
| wasting | wealth | 1 | 9748 | 0.2129 | 0.5969 | 0.2745 | 0.1644 | 0.0072 | 0.7590 | 0.3567 |
| wasting | wealth | 2 | 8473 | 0.1828 | 0.5926 | 0.2367 | 0.1473 | 0.0119 | 0.6546 | 0.4704 |
| wasting | wealth | 3 | 6780 | 0.1938 | 0.5969 | 0.2554 | 0.1534 | 0.0093 | 0.5868 | 0.5481 |
| wasting | wealth | 4 | 5908 | 0.1625 | 0.5990 | 0.2212 | 0.1339 | 0.0125 | 0.5167 | 0.6203 |
| wasting | wealth | 5 | 4717 | 0.1609 | 0.6067 | 0.2158 | 0.1325 | 0.0076 | 0.4361 | 0.6913 |
| underweight | age | 0-5 | 3808 | 0.2744 | 0.6560 | 0.4158 | 0.1868 | 0.0109 | 0.6191 | 0.5972 |
| underweight | age | 12-23 | 7401 | 0.3071 | 0.6819 | 0.4893 | 0.1936 | 0.0151 | 0.7228 | 0.5287 |
| underweight | age | 24-35 | 7364 | 0.3315 | 0.6696 | 0.4923 | 0.2041 | 0.0080 | 0.7649 | 0.4583 |
| underweight | age | 36-47 | 7266 | 0.3271 | 0.6681 | 0.4861 | 0.2031 | 0.0078 | 0.7749 | 0.4539 |
| underweight | age | 48-59 | 7663 | 0.3349 | 0.6651 | 0.4837 | 0.2063 | 0.0066 | 0.7783 | 0.4373 |
| underweight | age | 6-11 | 3669 | 0.2608 | 0.6738 | 0.4476 | 0.1768 | 0.0187 | 0.5904 | 0.6574 |
| underweight | sex | 1 | 19366 | 0.3221 | 0.6655 | 0.4774 | 0.2021 | 0.0110 | 0.7624 | 0.4543 |
| underweight | sex | 2 | 17805 | 0.3045 | 0.6810 | 0.4792 | 0.1931 | 0.0054 | 0.7020 | 0.5558 |
| underweight | residence | 1 | 7612 | 0.2740 | 0.6567 | 0.4195 | 0.1865 | 0.0176 | 0.5566 | 0.6605 |
| underweight | residence | 2 | 29559 | 0.3239 | 0.6754 | 0.4890 | 0.2007 | 0.0075 | 0.7730 | 0.4602 |
| underweight | wealth | 1 | 10124 | 0.4019 | 0.6556 | 0.5475 | 0.2235 | 0.0134 | 0.8845 | 0.2548 |
| underweight | wealth | 2 | 8820 | 0.3286 | 0.6521 | 0.4701 | 0.2067 | 0.0120 | 0.7867 | 0.4043 |
| underweight | wealth | 3 | 7090 | 0.3051 | 0.6518 | 0.4501 | 0.1987 | 0.0084 | 0.6768 | 0.5468 |
| underweight | wealth | 4 | 6176 | 0.2424 | 0.6459 | 0.3590 | 0.1751 | 0.0149 | 0.5277 | 0.6668 |
| underweight | wealth | 5 | 4961 | 0.2080 | 0.6509 | 0.3333 | 0.1565 | 0.0110 | 0.4147 | 0.7882 |

## Local outputs and limits

The Git-ignored private/phase4 directory holds 27 trained pipelines, cleaned data, the frozen selection manifest, per-column counts, schema, comparison.csv, intervals.csv, subgroups.csv, reliability.csv, weight_sensitivity.csv, paired.csv, importance.csv and confidential individual explanations. See the feature schema for exact commands. Tests check source integrity, age and target filtering, cluster separation, input leakage, threshold ties, hashes, saved predictions and SHAP reconstruction.

Before further use verify provenance and permission, obtain the exact country codebook and sample design, evaluate measurement availability and missingness during registration, and repeat validation in an independent local cohort. Recent illness, feeding, oedema and measurement technique cannot be checked in this source.
