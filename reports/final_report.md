# FinanKu Customer Risk Analytics & Unpaid Tagging Prediction

**Final Business Research Report**

Author: Najmi Fathan Widadi · December 2026 · Data source: MySkill, course *Data Analysis*, project *Prediction Model* (May 9, 2024)

> **How to read this report.** Every substantive statement carries an evidence label so that observations, statistics, model output, interpretation and advice are never mixed:
> **[Fact]** observed directly in the data · **[Association]** statistical relationship, not a cause · **[Model]** output of a predictive model ·
> **[Interpretation]** a reading of the results, not proven by the data · **[Recommendation]** advice supported by the findings.
> *Unpaid Tagging* has no official definition in the material provided. This report uses the neutral terms **tagged** (indicator = 1) and **non-tagged** (= 0) and makes **no claim about loan default, delinquency or future credit risk**.

**Terminology and currency.** All monetary values (income and balances) are in **Indonesian Rupiah (IDR)**; "M" in band labels and figures means million Rupiah. The label *Avg. Annual Income/Month* does not state whether income is an annual or a monthly average, so income is analysed through bands and ranks. The table below fixes the terms used throughout the report.

| Term | Meaning in this project |
|---|---|
| **Unpaid Tagging** | Name of the binary indicator in the data (column `unpaid_tagging`). No official definition was provided, so it is **not** interpreted as default, delinquency or any other credit event. |
| **tag** | Short form for a customer's Unpaid Tagging value in one observation window. |
| **tagged / non-tagged** | Customers with Unpaid Tagging = 1 / = 0. |
| **tagging rate** | Share of customers that are tagged, in a group or a window. |
| **label** | The tag when it is used as the target of a model or compared between the two files (for example "label change"). |
| **Data All / Data Validasi** | The two files: Q1-Q4 (development window) and Q2-Q5 (shifted window). |
| **Rp, M** | Indonesian Rupiah; "M" in band labels and figures means million Rupiah (for example `<=18M` = up to Rp 18 million). |

---

## 1. Executive Summary

**Purpose.** Understand which customer characteristics and quarterly behaviours are associated with the Unpaid Tagging indicator in a banking case-study dataset (7,561 customers, two observation windows), and test whether a machine learning model can classify the indicator reliably when the observation window is shifted by one quarter.

**What was done.** Data audit, feature engineering, exploratory and statistical analysis, a PostgreSQL database with validation checks, classification models developed on one window and evaluated on the other, and a six-page Power BI dashboard. All code, SQL and documentation are in the public repository; the confidential customer-level data are not.

**Key findings.**
1. **[Fact]** The indicator is **not stable between the two files**: 2,042 of 7,561 customers (27.0%) have a different tag, and the tagging rate rises from 26.7% to 35.8%. The customers whose tag changed cannot be told apart from the others using the observed behaviour.
2. **[Association]** Age, income band, city and branch show **no detectable association** with the tag. The associated variables are the number of products held in the first quarter, balance level, activity, and credit-card status.
3. **[Fact]** The **611 customers without a credit card until the last quarter are 100% tagged** in the development window (66% in the other). This is unusual and is treated as a data-definition question, not as a behavioural driver.
4. **[Model]** A simple decision tree separates tagged from non-tagged customers well on held-out customers of the development window (ROC-AUC 0.775; recall 0.65 at the chosen threshold).
5. **[Model]** On the shifted window the same model **loses most of its value** (ROC-AUC 0.570, recall 0.34) and its probabilities are badly calibrated (calibration slope 0.18). All model types lose a similar amount.
6. **[Interpretation]** The main reason is the **change in labels**, not drift in the behaviour the model relies on: if the development labels are flipped at random at the observed rates, the model's AUC drops to the observed value (0.596 simulated vs 0.597 observed).

**Bottom line.** The analysis supports using the data to **frame questions and design monitoring**, not to deploy the model on the shifted window. The most valuable outputs are the evidence that the tag is unstable, the list of data-owner questions, and a monitoring design.

**Priority recommendations** (details in Section 15): (1) obtain the definition and assignment rule of the tag per window before any operational use; (2) clarify the credit-card pattern and keep card information out of the primary model until then; (3) do not use the model on a shifted window without recalibration; (4) monitor calibration, label-flip rate, AUC and feature drift rather than accuracy alone.

---

## 2. Business Background

**[Interpretation]** Financial institutions follow customer segments and tagging indicators to understand behaviour, allocate attention and keep analytical processes reliable. Such work depends on two foundations: a clear definition of the indicator, and a validation approach that matches how the model would be used (a later period, not a re-labelled copy of the same period).

This project uses a **course case-study dataset** provided by MySkill (course *Data Analysis*, project *Prediction Model*, May 9, 2024), with permission to use it in a public portfolio. The dataset files are named FinanKu, and this report uses FinanKu as the name of the case; the data come from a course case study, and no claim is made that they represent the data of a real financial institution. The project is an independent portfolio project, not affiliated with or endorsed by MySkill.

---

## 3. Problem Statement

Banks need to (a) understand customer behaviour, (b) identify patterns associated with the Unpaid Tagging indicator, (c) monitor customer segments, and (d) establish reliable analytical processes. In this dataset three conditions make (d) hard:
- the definition of the indicator is **not provided**;
- the second file is a **shifted window of the same customers**, with a different tag, not a set of unseen customers;
- no calendar dates or data dictionary are available.

The problem is therefore twofold: **what is associated with the tag**, and **how far can a classification model be trusted when the window shifts**.

---

## 4. Project Objectives

| # | Objective | Answered in |
|---|---|---|
| 1 | Describe customer demographics and segments | Sections 5, 8 |
| 2 | Describe quarterly balance, product, activity and card behaviour | Section 8 |
| 3 | Measure associations with the tag, with effect sizes and uncertainty | Sections 8, 9 |
| 4 | Build a reproducible SQL database with validation | Section 10 |
| 5 | Build and evaluate classifiers with several metrics and a justified threshold | Sections 11, 12 |
| 6 | Evaluate on the shifted window and investigate drift and label change | Section 13 |
| 7 | Communicate results with a dashboard and a business report | Appendix A, Sections 14-18 |

**Business questions.** (Q1) Which segments show higher tagging rates? (Q2) How do balances, products and activity evolve? (Q3) How are they associated with tagging? (Q4) Can a model classify the tag reliably, at what operational trade-off? (Q5) How does the model behave on the shifted window?

---

## 5. Dataset Description

| Dataset | Window | Rows | Columns | Role |
|---|---|---|---|---|
| Data All | Q1-Q4 | 7,561 | 22 | Development |
| Data Validasi | Q2-Q5 | 7,561 | 22 | Shifted-window evaluation |

**Variables.** Customer ID; Branch Code (categorical, 18 values, each branch in exactly one city); City (Surabaya 3,767, Bandung 1,898, Jakarta 1,896); Age (22-70, median 45); Average annual income per month (in Indonesian Rupiah; the label does not say whether it is an annual or a monthly average; 251 zeros; analysed through bands and ranks); for each quarter: balance (Indonesian Rupiah), number of products, credit-card indicator, active-member indicator; and the Unpaid Tagging indicator.

**[Fact]** Both files contain the **same customers in the same order**, with identical profile data and **identical Q2-Q4 observations**. Only the tag differs between the files, and Data Validasi adds Q5. Consequently Data Validasi is a *shifted-window evaluation of the same population*, **not** a test on unseen customers. Q1-Q5 are not tied to calendar dates; any chronological reading depends on the data owner's confirmation.

**Confidentiality.** The original files are treated as confidential customer-level data: they are not in the repository, and every published figure, table and dashboard page is aggregated.

---

## 6. Data Quality Assessment

**[Fact]** Passed checks: no missing values; no duplicate customer IDs; identical customer population and ordering; identical profile and Q2-Q4 columns across files; no negative balances; binary indicators strictly 0/1.

| Anomaly | Evidence | Decision |
|---|---|---|
| Different target distribution | 26.70% vs 35.83% tagged; 2,042 labels differ (1,366 non-tagged to tagged, 676 tagged to non-tagged) | Retain both labels separately; analysed in Sections 8 and 13 |
| Credit-card indicator constant in Q4 and Q5 | All values 1 | Retain; exclude `card_end` from models |
| Credit-card indicator static in Q1-Q3 | 611 customers without a card until Q4 | Retain; **all 611 are tagged in Data All**; models compared with and without card information |
| Zero income | 251 customers (3.3%), **all aged 51 or over** (102 aged 51-60, 149 aged over 60) | Retain; add an indicator; no imputation |
| Zero balances | 34.8%, 26.4%, 20.5%, 15.4% (Q1-Q4) and 15.4% (Q5) | Retain; percentage change undefined when the start balance is 0 (kept as missing and flagged) |
| Products never decrease; up to 7 in Q5 | No downward movement in any quarter | Retain with documentation |
| Q5 level shift | Mean balance +9.66% from Q4 to Q5 (earlier about +0.1% per quarter); all 3,468 balance changes Q4 to Q5 are increases; active-member rate falls from 58.1% to 45.9% | Retain; examined as potential drift |
| Balance almost constant within a window | Balance-level features correlate above 0.99 | Keep one or two representatives in models |

**[Interpretation]** Several of these patterns (card status, Q5 shift, products that never decrease) are consistent with constructed or teaching data. They cannot be explained without the data owner, who was not reachable; they are therefore documented as open questions instead of being "fixed".

---

## 7. Data Preparation

**Principles.** No rows were deleted and no values imputed outside the modeling pipeline; the target is never used to build predictors; identifiers are never features; Branch Code is categorical.

**Feature engineering.** One function builds the same 30 features for both windows (Q1-Q4 for Data All, Q2-Q5 for Data Validasi), so that names and meanings are identical:
- *Profile:* age, branch, city, income, zero-income indicator.
- *Balance:* mean, minimum, maximum, standard deviation, start, end, absolute and percentage change (missing when the start balance is 0, with a flag), count of zero-balance quarters.
- *Products:* mean, minimum, maximum, start, end, change.
- *Activity:* rate, start, end, change, count of active quarters.
- *Credit card:* rate, count, start, end.

**Feature sets.** Because the card indicator is tied to the tag, two sets were defined and both evaluated: `no_card` (19 features, **primary**) and `with_card` (adds the card status at window start, **sensitivity check**). Constant columns and exact duplicates were removed.

**Leakage controls.** Preprocessing (median imputation, scaling, one-hot encoding) is fitted only on training data inside a pipeline, including inside each cross-validation fold; Data Validasi labels are never used for training or tuning.

---

## 8. Exploratory Data Analysis

### 8.1 Customer profile and demographic groups
**[Fact]** Half of the customers are in Surabaya; branches range from 196 to 977 customers and the four largest branches hold 49.8% of customers.
**[Fact]** Tagging rates by demographic group stay close to the overall rate. In Data All: city 25.8% to 27.4%, age group 25.7% to 27.7%, income band 25.1% to 28.3% (bands in Rp million: zero, up to 18, 18-23, 23-30, above 30). By branch the range is 19.2% (branch 1003) to 31.3% (branch 1015), with 196-977 customers per branch.
**[Association]** Only one of 18 branches has a 95% interval that excludes the overall rate in each window (branch 1003 in Data All, 1022 in Data Validasi). About one such result is expected by chance with 18 branches, so branch differences are weak evidence.

### 8.2 Quarterly behaviour
| | Q1 | Q2 | Q3 | Q4 | Q5 |
|---|---|---|---|---|---|
| Mean balance (Rp million) | 53.17 | 53.24 | 53.29 | 53.34 | 58.49 |
| Zero-balance customers | 34.8% | 26.4% | 20.5% | 15.4% | 15.4% |
| Mean number of products | 1.52 | 1.60 | 1.69 | 1.78 | 1.92 |
| Active-member rate | 50.4% | 52.3% | 54.6% | 58.1% | 45.9% |
| Credit-card ownership | 91.9% | 91.9% | 91.9% | 100% | 100% |

**[Fact]** Q1 to Q4 show a gradual change; Q5 breaks the pattern for balance (+9.66%) and activity (-12.2 percentage points).

![Quarterly behaviour (orange dashed segment: Q4 to Q5, Data Validasi only)](../figures/05_quarterly_behaviour.png)

### 8.3 Credit-card status
**[Fact]** The 611 customers without a card until Q4 (8.1% of customers) are **100% tagged in Data All** and make up 30.3% of all tagged customers; in Data Validasi the same customers are 66.0% tagged (403 of 611). Card holders have tagging rates of 20.3% (Data All) and 33.2% (Data Validasi).
**[Interpretation]** A perfect rate in a group of this size suggests that the card variable and the tag are linked by definition, process or construction. It is **not** presented as a behavioural driver.

![Tagging rate by credit-card status](../figures/07_tag_rate_card_status.png)

### 8.4 Products, balance and activity
**[Fact]** In Data All the tagging rate depends strongly and non-linearly on the number of products held **in the first quarter**:

| Products in Q1 (Data All) | Customers | Tagging rate |
|---|---|---|
| 1 | 3,969 | 35.1% |
| 2 | 3,280 | 10.5% |
| 3 or more | 312 | 89.7% |

**[Association]** Balance tier matters in Data All (no balance 18.8%, low 21.4%, mid 31.3%, high 31.7%) but much less in Data Validasi (33.1% to 38.3%). Activity shows a weak association. Associations are consistently weaker in Data Validasi.

### 8.5 Segmentation
A transparent rule-based segmentation (card status, product count, balance present or not) gives seven segments with tagging rates from 5.9% to 100% in Data All and 27.5% to 66.0% in Data Validasi. The ranking of segments is identical in both windows but the spread shrinks strongly. **[Interpretation]** The segmentation describes where tags concentrate; it should not be used as a decision rule until the card pattern is explained.

---

## 9. Statistical Analysis

**Methods and checks.** Chi-square tests with bias-corrected Cramér's V (all expected counts at least 50); Mann-Whitney U tests (variables are skewed) with rank-biserial correlation and Cohen's d; Newcombe-Wilson intervals for risk differences; logistic regression with odds ratios and likelihood-ratio tests; Holm correction for multiple tests. Effect sizes and intervals are interpreted before p-values.

**[Association] Categorical variables (Cramér's V, Holm-adjusted p).**

| Variable | Data All | Data Validasi |
|---|---|---|
| Credit-card status at window start | 0.49 (p < 0.0001) | 0.19 (p < 0.0001) |
| Number of products | 0.23 (p < 0.0001) | 0.06 (p < 0.0001) |
| Balance tier | 0.12 (p < 0.0001) | 0.03 (p = 0.11) |
| Active quarters (0-4) | 0.04 (p = 0.035) | 0.02 (p = 0.85) |
| City, branch, age group, income group | about 0 to 0.03 (p >= 0.59) | 0 to 0.02 (p = 1.00) |

**[Association] Numeric variables.** In Data All the largest standardized differences are small: active-status change d = +0.33, zero-balance quarters d = -0.27, balance level d = +0.24; age and income have d about 0.02. In Data Validasi all |d| are 0.08 or less.

**[Association] Logistic regression.** A linear model fits poorly (McFadden R-squared 0.062 in Data All, 0.004 in Data Validasi) because the relationships are non-linear. Among card holders in Data All, mid and high balance tiers have about three times the odds of being tagged compared with no balance (odds ratios 3.03 and 3.16), two products have lower odds than one (0.40) and four or more higher (3.45), and each additional active quarter lowers the odds by about 26% (0.74). **None of these effects persist in Data Validasi** (odds ratios 1.10, 1.22, 0.80, 1.08, 0.98).
A model including the card indicator cannot be estimated in Data All (perfect separation).

![Odds ratios, card holders only (log scale, 95% CI)](../figures/12_logit_forest_cardholders.png)

**[Interpretation]** Statistically detectable does not mean large: with 7,561 customers small effects reach significance, and all variables together give limited separation in the second window.

---

## 10. SQL Analysis

**Database.** A normalized PostgreSQL schema: `dim_branch` (18 rows), `dim_customer` (7,561), `dim_observation_window` (2), `fact_customer_quarterly` (37,805 = 7,561 customers x 5 quarters) and `fact_unpaid_tagging` (15,122 = 7,561 x 2 windows). Both labels are kept because they differ. The import script **verifies that Q2-Q4 are identical in both files before merging them into one canonical customer-quarter table** and stops without loading anything otherwise.

**Validation.** 18 checks (row counts, completeness, orphan keys, tag totals 2,019 and 2,709, label differences 2,042, zero-income 251, balance reconciliation with the staging tables) all passed when the scripts were executed locally on PostgreSQL 19 on 2026-11-28; a Python check confirmed that database totals equal the CSV totals.

**Analytical queries (13) and views (5).** Queries cover totals, tagging rates by city, branch, age and income (with ranks and gaps via window functions), quarterly averages with quarter-on-quarter change, demographic segment matrices, a window-to-window behaviour comparison and label transitions. Five aggregated views feed the dashboard and contain no customer identifiers.

**[Fact]** SQL results agree with the Python analysis (tagging rates, label transitions, the 611-customer card group). SQL additionally showed that **all 251 zero-income customers are aged 51 or over**, and that mean balance rises 9.66% from Q4 to Q5.

---

## 11. Machine Learning Methodology

- **Target and population.** Tagged = 1 (positive class). Development on Data All only; Data Validasi untouched until the final evaluation.
- **Split.** Stratified 80% training / 20% test (random seed fixed); model selection by stratified 5-fold cross-validation on the training part; the test set is used once.
- **Models.** Dummy baseline (class prior), logistic regression (linear baseline), decision tree, random forest and gradient boosting; small regularised hyper-parameter grids scored by ROC-AUC. Class imbalance (26.7% tagged) is mild and is handled by PR-AUC, recall and a tuned threshold instead of resampling.
- **Selection rule.** Among models within one standard error of the best cross-validated ROC-AUC, choose the simplest.
- **Metrics.** ROC-AUC, PR-AUC, precision, recall, specificity, F1, balanced accuracy, confusion matrices, Brier score, expected calibration error and calibration slope. Accuracy is never used alone.
- **Threshold.** Chosen on out-of-fold training predictions under a stated assumption: a missed tagged customer is costlier than an extra review (recall weighted twice, F2) and at most 40% of customers can be flagged. **Both numbers are illustrative; no cost or capacity data exist.**
- **Explainability.** Logistic coefficients, tree rules and permutation importance. Importance shows what the model uses, not what causes tagging.

---

## 12. Model Performance (development window)

**[Model] Primary feature set `no_card`.**

| Model | CV ROC-AUC | Test ROC-AUC | Test PR-AUC (baseline 0.267) | Brier | ECE |
|---|---|---|---|---|---|
| Dummy (class prior) | 0.500 | 0.500 | 0.267 | 0.196 | 0.000 |
| Logistic regression | 0.635 | 0.630 | 0.362 | 0.188 | 0.018 |
| **Decision tree (depth 4)** | 0.760 | **0.775** | 0.550 | 0.154 | 0.008 |
| Random forest | 0.762 | 0.772 | 0.589 | 0.157 | 0.044 |
| Gradient boosting | 0.768 | 0.778 | 0.588 | 0.155 | 0.022 |

Non-linear models clearly beat the linear baseline. Tree, forest and boosting are within one standard error, so the **decision tree is selected**; its probabilities are also the best calibrated. PR-AUC slightly favours forest and boosting, noted as a limitation.
**Sensitivity:** with the card indicator, ROC-AUC rises to about 0.85, but the gain comes from the variable tied to the tag, so it is not used as the primary result.

**[Model] Threshold.** At the default 0.50 the model flags only 9.9% of customers and finds 26.5% of tagged customers (accuracy 0.775, but the no-skill accuracy is 0.733). At the chosen **0.25** (test set, 1,513 customers): precision 0.490, recall 0.651, specificity 0.753, F1 0.559; 537 customers are flagged (35.5%): 263 of 404 tagged customers are found, 274 flagged customers are non-tagged and 141 tagged customers are missed.
**[Interpretation]** A false positive is extra review work on a non-tagged customer; a false negative is a missed tagged customer. Their real cost depends on the unknown meaning of the tag.

**[Model] What the model uses.** Permutation importance (drop in test ROC-AUC): number of products in the first quarter 0.235, first-quarter activity 0.036, mean balance 0.018; every other feature is near zero (age, income, city, branch, balance changes).

![Permutation importance (internal test)](../figures/18_permutation_importance.png)

---

## 13. Validation Results (shifted window)

**Design.** Same feature function (Q2-Q5), same fitted pipeline and fixed threshold, no tuning on Validasi labels. Results are shown for all 7,561 customers and for the 1,513 hold-out customers never used in training (identical picture).

| Primary model, threshold 0.25 | Internal test (Data All) | Validasi (all customers) | Validasi (hold-out) |
|---|---|---|---|
| Tagging rate | 26.7% | 35.8% | 36.8% |
| ROC-AUC | 0.775 | 0.570 | 0.570 |
| PR-AUC (lift over prevalence) | 0.550 (2.06x) | 0.411 (1.15x) | 0.425 (1.15x) |
| Precision / recall | 0.490 / 0.651 | 0.429 / 0.341 | 0.444 / 0.323 |
| F1 | 0.559 | 0.380 | 0.374 |
| Expected calibration error | 0.008 | 0.164 | 0.168 |

![ROC-AUC by model, internal test vs Data Validasi](../figures/20_internal_vs_validasi_auc.png)

**[Model] Calibration.** The model is no longer calibrated: calibration slope 0.18 (95% CI 0.14 to 0.21; 1.06 internally) and calibration-in-the-large +0.49 (mean predicted probability 27.8% vs 35.8% observed).

![Calibration, internal test vs Data Validasi](../figures/23_calibration_internal_vs_validasi.png)

**[Fact] Why the tagging rate rises.** 1,366 customers move from non-tagged to tagged (24.65% of the non-tagged) and 676 from tagged to non-tagged (33.48% of the tagged); because the non-tagged group is larger, the net effect is +690 tagged customers, which reproduces 35.83% exactly. The increase is a rate effect (+8.16 percentage points) rather than a mix effect (+0.97) of the +9.13 total.
**[Fact]** Flip rates are almost constant across product, activity and balance groups (24.0% to 25.7% and 30.4% to 35.7%); the model cannot predict who changes (AUC about 0.50).

**How much of the drop is labels and how much features?** ROC-AUC of the same model, hold-out customers:

| | Labels: Data All | Labels: Data Validasi |
|---|---|---|
| Features: Data All (Q1-Q4) | 0.775 | 0.600 |
| Features: Data Validasi (Q2-Q5) | 0.714 | 0.570 |

**[Model]** Label change costs about 0.17 AUC; shifted features a further 0.03 to 0.06. If the Data All labels were flipped **at random** at the observed rates, the expected AUC would be 0.596 (95% range 0.584-0.609); the observed value is 0.597.

![Observed AUC versus simulated random label flips](../figures/26_random_flip_simulation.png)

**[Fact] Drift.** The features the model relies on barely drift (PSI 0.027 for products at window start, 0.024 for mean balance, 0.001 for window-start activity); the large drift is in balance-change features (PSI 0.6 to 1.2) that the model hardly uses, driven by the Q5 balance jump.

![Feature drift (PSI), Data All vs Data Validasi](../figures/27_feature_drift_psi.png)

**[Fact] Anchoring.** In Data Validasi, tagging rates by Q1 product group are 39.3% (1 product), 28.9% (2) and 65.1% (3 or more); customers who had 2 products in Q1 and 3 or more in Q2 (n = 261) are tagged at 28.0%, like other 2-product customers. **[Interpretation]** The signal is attached to the Q1 product count, not to "the first quarter of the window"; window-relative features are fragile when the window shifts.

**Answers to the four validation questions.**
1. *Why does prevalence increase?* Label changes at rates unrelated to observed behaviour (above).
2. *Is the model calibrated?* No (slope 0.18).
3. *Do recall and precision deteriorate?* Yes: recall 0.651 to 0.341, precision 0.490 to 0.429 (lift 1.83 to 1.20).
4. *Do behaviour changes influence predictions?* Only slightly: mean predicted probability moves from 0.268 to 0.278 when the Q2-Q5 values replace the Q1-Q4 values.

---

## 14. Business Insights

| # | Insight | Type | Evidence strength |
|---|---|---|---|
| 1 | The tag is **not a stable customer attribute** across the two files (27% change, unrelated to observed behaviour) | Fact + interpretation | High (direct count; simulation) |
| 2 | Demographics and branch carry **no usable signal** for the tag | Association | High (tests, intervals; weak branch differences expected by chance) |
| 3 | Product count in the first quarter is the strongest signal, and **non-linear** (3+ products about 90% tagged, 2 products 10.5%) | Association + model | Medium (holds in one window only) |
| 4 | The credit-card group (611 customers) is **100% tagged** in one window: a definition or process link is likely | Fact + interpretation | High for the fact, low for the cause |
| 5 | Q5 behaves differently from Q1-Q4 (balance +9.66%, activity down 12 points) | Fact | High for the fact, unknown cause |
| 6 | A model that works inside one window **fails on the shifted window** (AUC 0.775 to 0.570, calibration slope 0.18) | Model | High (hold-out customers agree) |
| 7 | Accuracy hides the problem: at threshold 0.50 accuracy is 0.775 but only 26.5% of tagged customers are found | Model | High |

---

## 15. Business Recommendations

Recommendations are limited to what the evidence supports. **No financial benefit, saving or risk reduction is claimed.**

| # | Recommendation | Supported by | Confidence | Would change if |
|---|---|---|---|---|
| R1 | Obtain the **definition and assignment rule** of the tag for each window, and a data dictionary, before any operational use | Insight 1; undefined target | High | The owner confirms the tag is rule-based and stable |
| R2 | Ask the data owner to explain the **credit-card pattern** (all 611 customers without a card are tagged); keep card information out of the primary model until then | Insight 4; sensitivity results | High | The card variable is shown to be known before the tag is assigned |
| R3 | **Do not use the model on a shifted window** without recalibration and without a clear tag definition | Insight 6 | High | A time-based validation with real dates and a stable tag gives acceptable calibration |
| R4 | Monitor **calibration slope, calibration-in-the-large, label-flip rate, ROC-AUC/PR-AUC and PSI** of key features, not accuracy alone | Insights 1, 6, 7 | Medium to high | Monitoring needs differ in production |
| R5 | Prefer features that are **stable under window shifts** (for example fixed-lag features) and test them the same way | Insight 3 (Q1 anchoring) | Medium | Features anchored to the window start prove stable on real data |
| R6 | Treat the product-count pattern as a **hypothesis for business review**, not as a decision rule | Insight 3 | Medium | It reproduces in a stable, defined target |
| R7 | **Do not rank branches or cities** on tagging rate as if it measured performance | Insight 2 | High | A defined outcome and larger samples show real branch differences |
| R8 | Have the owner explain the data-quality patterns (zero income only at 51+, Q5 shift, products never decreasing) | Section 6 | Medium | They are confirmed as genuine behaviour |

---

## 16. Limitations

- The target has **no definition**; neither "default" nor "delinquency" can be inferred. Variable definitions (ActiveMember, the annual or monthly basis of income) and the calendar meaning of Q1-Q5 are working assumptions (see `reports/assumptions_and_limitations.md`).
- The validation uses the **same customers**; it is not a test on unseen customers and not a verified future period.
- The tag changes for 27% of customers between files, so a stable "truth" is missing; performance on either file is conditional on its own labels.
- The data come from a course case study and may be constructed; patterns may not reflect real banking behaviour.
- Threshold assumptions (cost asymmetry, 40% capacity) are illustrative.
- Group sizes for 4+ products and for single branches are small; wide uncertainty applies.
- The random-flip simulation shows consistency with random relabelling, not proof of it.
- PR-AUC slightly favours the forest and boosting models over the selected tree.
- The dashboard and SQL were built and run locally by the author; Power BI visuals were checked against the analytical tables.

---

## 17. Future Improvements

1. Obtain the tag definition, a data dictionary and calendar dates, then repeat the analysis with a **time-based split** (train earlier, test later) and **unseen customers**.
2. Analyse **label stability** formally (who changes, when, under which rule) and, if labels are noisy, use methods for noisy targets.
3. Recalibrate on a period with trusted labels and monitor calibration over time.
4. Test **fixed-lag features** (for example the value two quarters before the label) against window-relative features.
5. Add **cost and capacity data** to replace the illustrative threshold assumptions.
6. Add automated tests for the feature function and SQL, and a public synthetic demo dataset.
7. Dashboard: a single-page version with bookmarks, a drill-through page and refresh from the PostgreSQL views.

---

## 18. Conclusion

The project shows a complete analytical workflow on a banking case-study dataset: audited data, a documented feature process identical across windows, statistical tests with effect sizes, a reproducible SQL database, classification models with a justified threshold, and an honest shifted-window evaluation.
The substantive result is a **negative but important one**: a model that discriminates well inside one window (ROC-AUC 0.775) loses most of its value on the shifted window (0.570) because the tag itself changes for 27% of customers, not because the observed behaviour drifts. The most useful outputs for a bank are therefore the evidence of label instability, the targeted data-owner questions, and the monitoring design, rather than a deployable model.
No claim is made about default or future credit risk.

---

## Appendix A. Dashboard (Power BI)

Six aggregated pages (executive overview, demographics, behaviour, branches, model performance, validation and monitoring), built from tables exported by `scripts/export_dashboard_data.py` (no customer identifiers). The page-level checks against the analytical results are listed in `dashboard/POWERBI_BUILD_GUIDE.md`.

![Dashboard page 1: executive overview](../dashboard/screenshots/page1_executive_overview.png)

![Dashboard page 6: validation and model monitoring](../dashboard/screenshots/page6_validation_monitoring.png)

## Appendix B. Evidence map

| Topic | Source in the repository |
|---|---|
| Data audit and quality | `notebooks/01_data_audit.ipynb`, `reports/data_quality_report.md` |
| Feature engineering | `notebooks/02_data_cleaning_feature_engineering.ipynb`, `src/feature_engineering.py`, `reports/data_dictionary.md` |
| EDA | `notebooks/03_exploratory_data_analysis.ipynb`, `reports/eda_findings.md` |
| Statistics | `notebooks/04_statistical_analysis.ipynb`, `reports/statistical_findings.md` |
| SQL | `sql/` (scripts, schema documentation, execution log) |
| Machine learning | `notebooks/05_machine_learning.ipynb`, `reports/ml_findings.md` |
| Validation | `notebooks/06_validation_and_robustness.ipynb`, `reports/validation_results.md`, `reports/model_comparison.csv` |
| Dashboard | `dashboard/`, `scripts/export_dashboard_data.py` |
| Assumptions | `reports/assumptions_and_limitations.md` |

## Appendix C. Reproducibility

```text
python -m venv .venv && .venv\Scripts\activate && pip install -r requirements.txt
# place the confidential CSV files in data/raw/ (not included), then run notebooks 01 to 06 in order
python scripts/export_dashboard_data.py
```
