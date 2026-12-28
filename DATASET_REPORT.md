# Phase 4 · source inspection

**Unverified local extract.** The supplied name india_kr.csv suggests an Indian child recode. There is no original survey identifier, year, country code, extraction script, data dictionary, authorization notice or license in the CSV. Neither row count nor compatible coding authenticates it as NFHS. Analyses assume the descriptive headers and provisional mapping below. Confirm the source, permissions and representativeness with the data custodian before further use. No redistribution or deployment clearance is implied.

Read-only SHA-256 before and after processing: `8892fe8075cbe172dd7643b28d3bab569fcaf7b7734fd8799cbc89069a53df1e`. There are 232,920 rows and 22 numeric columns, all observed values integer-coded. Zero identical complete rows. Without household, mother and child identifiers, unique children and siblings cannot be verified. Missing ages and sampling mechanisms could create selection bias.

## Column audit

Raw quantiles include coded responses. Blank counts are parser missing values. Float64 reflects blank numeric cells. The modes column lists the three most frequent observed codes and counts where available. Complete per-value frequency tables stay in the private output directory.

| field | dtype | blank | distinct | min | Q1 | median | Q3 | max | modes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| child_age_months | float64 | 11657 | 60 | 0 | 14 | 30 | 45 | 59 | 53 (4069), 54 (4062), 4 (4053) |
| child_sex | int64 | 0 | 2 | 1 | 1 | 1 | 2 | 2 | 1 (120665), 2 (112255) |
| birth_order | int64 | 0 | 16 | 1 | 1 | 2 | 3 | 16 | 1 (89139), 2 (76519), 3 (36515) |
| preceding_birth_interval_months | float64 | 89900 | 246 | 5 | 23 | 32 | 48 | 280 | 24 (4548), 22 (4532), 25 (4528) |
| size_at_birth | int64 | 0 | 6 | 1 | 3 | 3 | 3 | 8 | 3 (163929), 2 (26566), 4 (18090) |
| birth_weight_grams | int64 | 0 | 1018 | 500 | 2500 | 3000 | 3300 | 9998 | 3000 (49663), 2500 (41044), 9996 (19358) |
| mother_age_years | int64 | 0 | 35 | 15 | 24 | 27 | 30 | 49 | 25 (24275), 26 (19447), 28 (18786) |
| mother_education | int64 | 0 | 4 | 0 | 1 | 2 | 2 | 3 | 2 (119864), 0 (51210), 3 (31765) |
| mother_height_mm | float64 | 82 | 803 | 800 | 1482 | 1519 | 1562 | 9996 | 9994 (3831), 1512 (2750), 1523 (2433) |
| mother_bmi_x100 | float64 | 5910 | 2961 | 1202 | 1912 | 2128 | 2385 | 9998 | 2130 (332), 2169 (332), 2069 (322) |
| wealth_quintile | int64 | 0 | 5 | 1 | 1 | 2 | 4 | 5 | 1 (63406), 2 (54463), 3 (45083) |
| residence_type | int64 | 0 | 2 | 1 | 2 | 2 | 2 | 2 | 2 (185721), 1 (47199) |
| state_code | int64 | 0 | 36 | 1 | 9 | 17 | 23 | 37 | 9 (35766), 10 (21040), 23 (16280) |
| drinking_water_source | int64 | 0 | 17 | 11 | 12 | 21 | 21 | 97 | 21 (87590), 11 (35437), 12 (30047) |
| toilet_type | float64 | 1 | 13 | 11 | 12 | 13 | 31 | 97 | 12 (92019), 31 (48883), 13 (31436) |
| household_size | int64 | 0 | 31 | 1 | 4 | 6 | 7 | 35 | 5 (46821), 6 (41608), 4 (41383) |
| psu | int64 | 0 | 29770 | 101 | 18029 | 34604 | 56234 | 93242 | 87240 (45), 87821 (45), 87539 (43) |
| strata | int64 | 0 | 2709 | 11 | 8471 | 22622 | 46022 | 93223 | 87523 (378), 87221 (365), 8421 (355) |
| sample_weight_x1000000 | int64 | 0 | 29345 | 3462 | 425698 | 780489 | 1.28858e+06 | 3.75859e+07 | 366971 (114), 245745 (69), 378461 (69) |
| height_for_age_zscore_x100 | float64 | 21831 | 1203 | -600 | -243 | -140 | -26 | 9998 | 9998 (5045), -158 (597), -180 (587) |
| weight_for_age_zscore_x100 | float64 | 21236 | 1099 | -600 | -222 | -140 | -57 | 9998 | 9998 (1141), -119 (750), -169 (744) |
| weight_for_height_zscore_x100 | float64 | 18389 | 1003 | -500 | -161 | -68 | 31 | 9998 | 9998 (7661), 9996 (5183), -110 (738) |

## Interpretation and evidence

These are candidate equivalents in the [DHS VII recode manual](https://dhsprogram.com/pubs/pdf/DHSG4/Recode7_DHS_10Sep2018_DHSG4.pdf) and [DHS VII recode map](https://dhsprogram.com/pubs/pdf/DHSG4/Recode7_Map_31Aug2018_DHSG4.pdf). The specific survey's local extensions remain unknown.

- Child age corresponds to a completed-month field such as B19 or HW1. Child sex corresponds to B4. Birth order and preceding interval correspond to BORD and B11. B11 counts months between distinct births, so missing multiples cannot be resolved without additional fields. M18 is perceived birth size and M19 is weight at birth in grams.
- Mother age, education, height and BMI correspond to V012, V106, V438 and V445. The height unit is a millimetre, equivalent to one tenth of a centimetre. BMI uses two implied decimals.
- Wealth, residence, state, water, sanitation and household size resemble V190, V025, V024, V113, V116 and V136. Country-specific categories are kept nominal. State names are intentionally left unresolved. Wealth is relative within a survey. No direct income or illness markers are provided.
- Sampling fields resemble V021, V022 or V023, and V005. All 29,770 PSU codes are positive. No PSU spans more than one state, stratum, residence class or raw sampling weight. Thus the raw PSU key is consistent and unambiguous across the observed nesting fields. Reuse inside an identical nesting combination cannot be ruled out. Grouping all rows with the same PSU is conservative. There are 36 state codes and 2,709 strata.
- The three scores correspond to HW70 (height for age), HW71 (weight for age) and HW72 (weight for height), each multiplied by 100. Reference and measurement quality cannot be independently reconstructed without dates and original measurements.

## Quality considerations

The two most common birth weights are 3,000 and 2,500 g, suggesting heaping. Missing age occurs in 11,657 rows with no observed outcome scores. The sample contains no vaccination, recent illness, feeding or oedema variables. There is no validated future outcome or repeat-child linkage. The observations support cross-sectional status estimation only. See [cleaning decisions](PREPROCESSING_REPORT.md) and the [feature schema](phase4/FEATURE_SCHEMA.md).
