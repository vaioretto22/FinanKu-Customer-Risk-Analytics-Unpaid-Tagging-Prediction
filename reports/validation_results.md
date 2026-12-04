# Validation Results (Phase 7)

Notebook: `notebooks/06_validation_and_robustness.ipynb`. Aggregate metrics for all models: `reports/model_comparison.csv`. Figures `20`-`28`.

## 1. What this validation is
Data Validasi contains the **same 7,561 customers** as Data All, with Q2-Q4 identical, a new quarter Q5 and a different tag. It is a **shifted-window
evaluation of the same population**, not validation on unseen customers. The tag is not a stable customer attribute: 2,042 customers (27%) have a different label in the two files.
No calendar dates or official definitions exist, so a chronological reading ("later period", "future") depends on the data owner's confirmation. Nothing here supports a claim about future credit default.

Method: the same feature function (Q2-Q5 instead of Q1-Q4), the same fitted training pipeline, same feature names and order (checked by assertion). **Nothing was trained or tuned on Validasi labels**; the threshold stays at the Phase 6 value (0.25).
Because customers in the training set also appear in Data Validasi, results are reported on all 7,561 customers and on the **1,513 hold-out customers** never used in training; both give the same picture.

## 2. Primary model: decision tree, `no_card` features, threshold 0.25
| | Internal test (Data All) | Validasi (all customers) | Validasi (hold-out customers) |
|---|---|---|---|
| Tagging rate (prevalence) | 26.7% | 35.8% | 36.8% |
| ROC-AUC | 0.775 | 0.570 | 0.570 |
| PR-AUC (lift over prevalence) | 0.550 (2.06x) | 0.411 (1.15x) | 0.425 (1.15x) |
| Precision | 0.490 | 0.429 | 0.444 |
| Recall | 0.651 | 0.341 | 0.323 |
| Specificity | 0.753 | 0.747 | 0.765 |
| F1 | 0.559 | 0.380 | 0.374 |
| Balanced accuracy | 0.702 | 0.544 | 0.544 |
| Customers flagged | 35.5% | 28.5% | 26.8% |
| Brier score | 0.154 | 0.261 | 0.264 |
| Expected calibration error | 0.008 | 0.164 | 0.168 |

Precision looks only slightly lower, but the prevalence is higher, so the lift of precision over prevalence falls from 1.83 to 1.20. On the shifted window the model ranks customers only slightly better than chance (AUC 0.57).

### Other models (test ROC-AUC, internal test then Validasi)
| Model | `no_card` | `with_card` |
|---|---|---|
| Logistic regression | 0.630 then 0.522 | 0.762 then 0.565 |
| Decision tree | 0.775 then 0.570 | 0.847 then 0.604 |
| Random forest | 0.772 then 0.570 | 0.851 then 0.602 |
| Gradient boosting | 0.778 then 0.572 | 0.849 then 0.595 |

All models lose a similar amount, so the drop is not specific to the selected model. The card indicator adds about 0.03 AUC on Validasi, much less than the 0.07 it adds internally.

## 3. Answers to the validation questions
**Is the model still calibrated?** No. Calibration slope is 0.18 (95% CI 0.14 to 0.21; 1.06 internally) and calibration-in-the-large is +0.49: the model predicts 27.8% on average while 35.8% of customers are tagged, and its probabilities are far too extreme.
This is a diagnostic; the model was not recalibrated.

**Do recall and precision deteriorate?** Yes. Recall falls from 0.651 to 0.341 and F1 from 0.559 to 0.380. Precision falls from 0.490 to 0.429, a larger relative loss once the higher prevalence is considered. The model flags fewer customers (28.5%) even though more customers are tagged.

**Why does the tagging rate increase (26.7% to 35.8%)?**
- Observed fact: 1,366 customers changed from non-tagged to tagged (24.65% of the 5,542 non-tagged) and 676 from tagged to non-tagged (33.48% of the 2,019 tagged). Because the non-tagged group is larger, the net effect is +690 tagged customers; the identity 0.2670 x (1 - 0.3348) + 0.7330 x 0.2465 = 0.3583 reproduces the Validasi rate exactly.
- The increase is a **rate effect, not a mix effect**: by product count at window start, mix effect +0.97 pp and rate effect +8.16 pp of the +9.13 pp change. By card status, card holders move from 20.3% to 33.2% and the no-card group (n = 611) from 100% to 66.0%.
- The customers who changed label are **not distinguishable by observed behaviour**: flip rates are close to constant across groups (non-tagged to tagged 24.0% to 25.7%, tagged to non-tagged 30.4% to 35.7% across product, activity and balance groups). The model cannot predict who changes (AUC about 0.50).
- Why labels change cannot be determined from this data (different rule per window, noise, or missing information).

**Do behaviour changes influence the predictions?** Only a little. Replacing a feature by the same customer's Q2-Q5 value shows that the product count at window start raises the mean predicted probability by +0.018 and window-start activity lowers it by -0.009; net 0.268 to 0.278.

## 4. How much of the drop is label change and how much is shifted features
ROC-AUC of the same model (hold-out customers; all customers in brackets):
| | labels: Data All | labels: Data Validasi |
|---|---|---|
| features: Data All (Q1-Q4) | 0.775 (0.769) | 0.600 (0.597) |
| features: Data Validasi (Q2-Q5) | 0.714 (0.705) | 0.570 (0.570) |

- **Label change** costs about 0.17 AUC (0.775 to 0.600). If the Validasi labels were the Data All labels flipped **at random** at the observed rates, the simulated AUC would be 0.596 (95% range 0.584 to 0.609); the observed value is 0.597. The label change therefore explains the loss completely, and is consistent with changes that are unrelated to observed behaviour.
- **Shifted features** cost a further 0.03 to 0.06 AUC (0.775 to 0.714; 0.600 to 0.570).
- **The signal is tied to the Q1 product count, not to the start of the window.** In Data Validasi, tagging rates by Q1 product group are 39.3% (1 product), 28.9% (2) and 65.1% (3+), while by Q2 group they are 39.1%, 30.1% and 48.2%. Customers who had 2 products in Q1 and 3+ in Q2 (n = 261) are tagged at 28.0%, like other 2-product customers, not like the 3+ group (65.1%).
  A window-relative feature (products at the start of the window) therefore mixes two kinds of customers in Data Validasi.

## 5. Feature drift (same customers, Q1-Q4 vs Q2-Q5)
| Feature | PSI | Reading |
|---|---|---|
| balance_change_pct, balance_std, balance_change_abs | 1.24, 0.63, 0.62 | Large, caused by the Q5 balance jump (all Q4 to Q5 balance changes are increases) |
| n_zero_balance_quarters | 0.34 | Large |
| active_rate | 0.10 | Moderate |
| products and activity at window start, balance_mean | 0.001 to 0.03 | Small |
| age, income | 0 | Identical profile data |

The features the model relies on (`products_start`, `active_start`, `balance_mean`) drift very little (PSI at most 0.03). The large drift is in features the model barely uses.
So the performance loss is not explained by input drift; the relationship between behaviour and the tag changed (see section 4).

## 6. Errors on the shifted window (threshold 0.25)
- 1,785 false negatives and 1,229 false positives (Validasi).
- Customers with 2 products at window start (n = 3,338) are never flagged, yet 30.1% of them are tagged: **1,006 of 2,709 tagged customers** are missed by construction.
- Customers with 3+ products at window start are all flagged, but only 48.2% of them are tagged (89.7% in Data All).
- Customers without a card at window start (n = 611) are tagged at 66.0% (100% in Data All); the model flags 45% of them.

## 7. Conclusions
1. The model does **not** hold up on the shifted window: AUC 0.775 to 0.570, recall 0.65 to 0.34, and calibration breaks down. A model with these properties should not be used on this window without recalibration and clarification of the tag definition.
2. The main reason is the change in labels (27% of customers change tag, unrelated to observed behaviour), not a drift of the features the model uses.
3. Part of the signal found in Phase 6 is anchored on the first quarter (Q1 product count). Window-relative features are therefore fragile in this data.
4. All conclusions are descriptive for this dataset; they do not prove what the tag means or that any variable causes tagging.

## 8. Limitations
- Same customers in both files; unconfirmed chronology and definitions; no ground truth for the tag.
- Threshold sweeps and recalibration diagnostics on Validasi are descriptive and were not used to select anything.
- The random-flip simulation shows consistency with random relabelling, not proof of it.

## 9. Recommended next steps (data and monitoring, not business actions)
- Ask the data owner (if ever possible) how the tag is assigned in each window and why the card pattern exists.
- Monitor calibration (slope, calibration-in-the-large) and flip rate between periods, not only AUC.
- Prefer features that are stable under window shifts (for example fixed-lag features) and test them in the same way.
