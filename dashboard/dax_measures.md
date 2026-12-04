# DAX measures

Create a measure table (**Home -> Enter data**, name it `_Measures`, load an empty table, then **New measure**) and paste each measure below.
Table and column names match the CSV files exported by `scripts/export_dashboard_data.py`.
Terms: *tagged* = Unpaid Tagging 1 (definition not provided; not interpreted as default). Monetary values are in Indonesian Rupiah (IDR).

**Rule: never average a column of rates.** Always sum the counts, then divide (`DIVIDE` returns blank instead of an error when the denominator is 0).

## 1. Customers and tagging (tables `tagging_cube`, `dim_window`)
```dax
Customers =
CALCULATE ( SUM ( tagging_cube[customers] ), REMOVEFILTERS ( dim_window ), dim_window[window_id] = 1 )
-- The same 7,561 customers appear in both windows, so customers are always counted once (window 1).
-- REMOVEFILTERS clears every filter on dim_window (including window_name from a slicer or a table row);
-- without it the measure is blank for the Data Validasi row.

Customers (selected window) = SUM ( tagging_cube[customers] )

Tagged = SUM ( tagging_cube[tagged] )

Non-tagged = [Customers (selected window)] - [Tagged]

Tagging Rate = DIVIDE ( [Tagged], [Customers (selected window)] )

Tagging Rate - Data All = CALCULATE ( [Tagging Rate], REMOVEFILTERS ( dim_window ), dim_window[window_id] = 1 )

Tagging Rate - Validasi = CALCULATE ( [Tagging Rate], REMOVEFILTERS ( dim_window ), dim_window[window_id] = 2 )

Tagging Rate Change (pp) = ( [Tagging Rate - Validasi] - [Tagging Rate - Data All] ) * 100

Overall Tagging Rate =
CALCULATE (
    [Tagging Rate],
    ALL ( dim_city ), ALL ( dim_branch ), ALL ( dim_age_group ), ALL ( dim_income_group )
)
-- keeps the window filter, removes demographic filters

Lift vs Overall = DIVIDE ( [Tagging Rate], [Overall Tagging Rate] )

% of Customers = DIVIDE ( [Customers (selected window)], CALCULATE ( [Customers (selected window)], ALLSELECTED () ) )

% of Tagged = DIVIDE ( [Tagged], CALCULATE ( [Tagged], ALLSELECTED () ) )
```

## 2. Uncertainty for small groups (Wilson 95% interval)
```dax
Wilson Lower 95% =
VAR n = [Customers (selected window)]
VAR p = DIVIDE ( [Tagged], n )
VAR z = 1.96
VAR d = 1 + z ^ 2 / n
VAR c = p + z ^ 2 / ( 2 * n )
VAR h = z * SQRT ( p * ( 1 - p ) / n + z ^ 2 / ( 4 * n ^ 2 ) )
RETURN DIVIDE ( c - h, d )

Wilson Upper 95% =
VAR n = [Customers (selected window)]
VAR p = DIVIDE ( [Tagged], n )
VAR z = 1.96
VAR d = 1 + z ^ 2 / n
VAR c = p + z ^ 2 / ( 2 * n )
VAR h = z * SQRT ( p * ( 1 - p ) / n + z ^ 2 / ( 4 * n ^ 2 ) )
RETURN DIVIDE ( c + h, d )

Small Group Flag = IF ( [Customers (selected window)] < 100, "n < 100: interpret with caution", "" )
```

## 3. Branch ranking
```dax
Branch Rate Rank =
IF (
    ISINSCOPE ( dim_branch[branch_code] ),
    RANKX ( ALLSELECTED ( dim_branch[branch_code] ), [Tagging Rate], , DESC, DENSE )
)
-- blank on city and total rows; in a matrix grouped by city it ranks within the city

Cumulative % of Customers =
VAR cur = [Customers (selected window)]
VAR t = ADDCOLUMNS ( ALLSELECTED ( dim_branch[branch_code] ), "@c", [Customers (selected window)] )
RETURN DIVIDE ( SUMX ( FILTER ( t, [@c] >= cur ), [@c] ), SUMX ( t, [@c] ) )
-- share of customers held by this branch and all larger branches (concentration)
```

## 4. Quarterly behaviour (table `quarterly_behavior`, related to `dim_quarter`, `dim_city`, `dim_age_group`, `dim_income_group`)
```dax
Avg Balance = DIVIDE ( SUM ( quarterly_behavior[total_balance] ), SUM ( quarterly_behavior[customers] ) )
-- values are in Indonesian Rupiah (IDR)

Zero-balance Rate = DIVIDE ( SUM ( quarterly_behavior[zero_balance_customers] ), SUM ( quarterly_behavior[customers] ) )

Avg Products = DIVIDE ( SUM ( quarterly_behavior[total_products] ), SUM ( quarterly_behavior[customers] ) )

Active-member Rate = DIVIDE ( SUM ( quarterly_behavior[active_customers] ), SUM ( quarterly_behavior[customers] ) )

Credit-card Rate = DIVIDE ( SUM ( quarterly_behavior[card_customers] ), SUM ( quarterly_behavior[customers] ) )
```

## 5. Window comparison (table `window_comparison`, related to `dim_window`)
```dax
Avg Balance Start = DIVIDE ( SUM ( window_comparison[balance_start_total] ), SUM ( window_comparison[customers] ) )
Avg Balance End   = DIVIDE ( SUM ( window_comparison[balance_end_total] ), SUM ( window_comparison[customers] ) )
Avg Products Start = DIVIDE ( SUM ( window_comparison[products_start_total] ), SUM ( window_comparison[customers] ) )
Avg Products End   = DIVIDE ( SUM ( window_comparison[products_end_total] ), SUM ( window_comparison[customers] ) )
Active Rate Start = DIVIDE ( SUM ( window_comparison[active_start_customers] ), SUM ( window_comparison[customers] ) )
Active Rate End   = DIVIDE ( SUM ( window_comparison[active_end_customers] ), SUM ( window_comparison[customers] ) )
Balance Decreased % = DIVIDE ( SUM ( window_comparison[balance_decreased_customers] ), SUM ( window_comparison[customers] ) )
```

## 6. Segments (table `segment_tagging`, related to `dim_window`)
```dax
Seg Customers = SUM ( segment_tagging[customers] )
Seg Tagged    = SUM ( segment_tagging[tagged] )
Seg Tagging Rate = DIVIDE ( [Seg Tagged], [Seg Customers] )
```

## 7. Label changes between windows (table `label_transitions`, standalone)
```dax
Customers Changed = CALCULATE ( SUM ( label_transitions[customers] ), label_transitions[change_status] = "Changed" )
Share Changed = DIVIDE ( [Customers Changed], SUM ( label_transitions[customers] ) )
```

## 8. Model metrics (tables `ml_metrics_primary`, `model_comparison`, standalone)
Use a single-select slicer on `dim_dataset[dataset]` (do not leave several datasets selected).
```dax
ROC-AUC     = CALCULATE ( AVERAGE ( ml_metrics_primary[value] ), ml_metrics_primary[metric] = "roc_auc" )
PR-AUC      = CALCULATE ( AVERAGE ( ml_metrics_primary[value] ), ml_metrics_primary[metric] = "pr_auc" )
Precision   = CALCULATE ( AVERAGE ( ml_metrics_primary[value] ), ml_metrics_primary[metric] = "precision" )
Recall      = CALCULATE ( AVERAGE ( ml_metrics_primary[value] ), ml_metrics_primary[metric] = "recall" )
F1 Score    = CALCULATE ( AVERAGE ( ml_metrics_primary[value] ), ml_metrics_primary[metric] = "f1" )
Specificity = CALCULATE ( AVERAGE ( ml_metrics_primary[value] ), ml_metrics_primary[metric] = "specificity" )
Balanced Accuracy = CALCULATE ( AVERAGE ( ml_metrics_primary[value] ), ml_metrics_primary[metric] = "balanced_accuracy" )
Brier Score = CALCULATE ( AVERAGE ( ml_metrics_primary[value] ), ml_metrics_primary[metric] = "brier" )
Calibration Error (ECE) = CALCULATE ( AVERAGE ( ml_metrics_primary[value] ), ml_metrics_primary[metric] = "ece" )
Prevalence  = CALCULATE ( AVERAGE ( ml_metrics_primary[value] ), ml_metrics_primary[metric] = "prevalence" )
Decision Threshold = CALCULATE ( AVERAGE ( ml_metrics_primary[value] ), ml_metrics_primary[metric] = "threshold" )

Precision Lift = DIVIDE ( [Precision], [Prevalence] )

-- model comparison (all models, both splits)
AUC (model comparison)    = AVERAGE ( model_comparison[roc_auc] )
PR-AUC (model comparison) = AVERAGE ( model_comparison[pr_auc] )

-- confusion matrix and calibration
Confusion Customers = SUM ( ml_confusion[customers] )
Confusion Row % = DIVIDE ( [Confusion Customers], CALCULATE ( [Confusion Customers], REMOVEFILTERS ( ml_confusion[predicted] ) ) )
-- removes only the "predicted" filter; ALLEXCEPT would also drop the dataset filter that arrives through dim_dataset
Mean Predicted = AVERAGE ( ml_calibration_bins[mean_predicted] )
Observed Rate  = AVERAGE ( ml_calibration_bins[observed_rate] )
```

## 9. Dynamic text for headers
```dax
Page Footer = "Data: MySkill case-study dataset (aggregated). Unpaid Tagging definition not provided; results are associations, not causes."
```

## Format strings
Percent measures: **Modeling -> Format -> Percentage, 1 decimal**. Metric measures (AUC, precision, recall, F1): **Decimal, 3 places**. Counts: **Whole number with thousands separator**. Money measures (Avg Balance, Avg Balance Start/End): Indonesian Rupiah, for example the custom format `"Rp "#,0` or, in millions, `"Rp "0.00,," M"`.
