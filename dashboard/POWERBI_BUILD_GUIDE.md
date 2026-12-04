# Power BI build guide (Phase 8)

Goal: a six-page dashboard (plus one hidden drill-through page) built **only from aggregated tables**. No customer identifier and no customer-level prediction is ever loaded.
Terms: *tagged* = Unpaid Tagging 1 (definition not provided). Monetary values are in Indonesian Rupiah (IDR); "M" means million Rupiah. The guide was written from standard Power BI Desktop features; menu names can differ slightly between versions.

## 0. Prerequisites
- Power BI Desktop (Windows; install from the Microsoft Store or microsoft.com). No sign-in is needed to build a report.
- The project Python environment (`.venv`) and the notebooks 05 and 06 already run (`models/final_model_no_card.joblib` and `reports/model_comparison.csv` exist).

## 1. Export the data
From the project root, with `.venv` active:
```bat
python scripts/export_dashboard_data.py
python scripts/export_dashboard_data.py --check-sql      :: optional, needs PostgreSQL running and .env filled in
```
The script prints a reconciliation line (7,561 customers; 2,019 / 2,709 tagged; 2,042 label changes) and writes 19 CSV files to `dashboard/data/` (git-ignored).

| File | Grain | Used on |
|---|---|---|
| `tagging_cube` | window x city x branch x age group x income group | Pages 1, 2, 4 |
| `quarterly_behavior` | quarter x city x age group x income group | Page 3 |
| `window_comparison` | one row per window (start vs end quarter totals) | Pages 3, 6 |
| `segment_tagging` | window x products/balance tier/activity/card at window start | Pages 2, 3 |
| `label_transitions` | tag in Data All x tag in Data Validasi | Pages 1, 6 |
| `ml_metrics_primary` | dataset x metric (long format) | Pages 5, 6 |
| `ml_confusion`, `ml_threshold_sweep`, `ml_calibration_bins`, `ml_feature_importance` | primary-model diagnostics | Pages 5, 6 |
| `model_comparison` | model x feature set x split | Pages 5, 6 |
| `drift_psi` | feature drift (PSI) | Page 6 |
| `dim_window`, `dim_city`, `dim_branch`, `dim_age_group`, `dim_income_group`, `dim_quarter`, `dim_dataset` | dimensions | slicers and axes |

## 2. Load the data (Power Query)
1. **Home -> Transform data** to open Power Query. **Home -> Manage parameters -> New parameter**: name `DataFolder`, type Text, value = the full path to `dashboard/data` (for example `D:\...\FinanKu...\dashboard\data`).
2. **Home -> New source -> Blank query** for each table, then **Advanced editor** and paste the template (change the file name and the column types). Using `"en-US"` is important:
   your Windows regional settings probably use a **comma as decimal separator** (Indonesian locale), and without an explicit culture Power BI may read `0.2670` as `2670`.
```m
let
    Source   = Csv.Document(File.Contents(DataFolder & "\tagging_cube.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed    = Table.TransformColumnTypes(Promoted, {
                 {"window_id", Int64.Type}, {"window_name", type text}, {"city", type text}, {"branch_code", type text},
                 {"age_group", type text}, {"income_group", type text}, {"customers", Int64.Type}, {"tagged", Int64.Type}}, "en-US")
in
    Typed
```
Rename each query to the file name without `.csv` (for example `tagging_cube`).
Alternative without M: **Get data -> Text/CSV**, then in the preview choose **Transform data** and set each column type with **Using locale... -> English (United States)**.

**Column types** (everything not listed: whole number for counts, Decimal number for balances, rates, metrics; text for labels):
| Table | Must be Text | Must be whole number |
|---|---|---|
| `tagging_cube`, `dim_branch` | `branch_code` (a code, not a number; must match in both tables) | `window_id`, `customers`, `tagged` |
| `dim_window`, `segment_tagging`, `window_comparison` | window name and quarter columns | `window_id` |
| `dim_quarter` | `quarter_label` | `quarter_order` |
| `ml_*`, `model_comparison`, `drift_psi` | dataset, metric, feature, model, split labels | `bin`, `n` |

3. Disable automatic date tables (**File -> Options -> Current file -> Data load -> Time intelligence -> Auto date/time off**): there are no dates, and the quarter labels Q1-Q5 must not be read as calendar dates.
4. **Close and apply**.

## 3. Data model (Model view)
Create these relationships (all **Many-to-one**, single direction, from the dimension to the fact table):

| From (one side) | To (many side) |
|---|---|
| `dim_window[window_id]` | `tagging_cube[window_id]`, `segment_tagging[window_id]`, `window_comparison[window_id]` |
| `dim_city[city]` | `dim_branch[city]` and `quarterly_behavior[city]` |
| `dim_branch[branch_code]` | `tagging_cube[branch_code]` |
| `dim_age_group[age_group]` | `tagging_cube[age_group]`, `quarterly_behavior[age_group]` |
| `dim_income_group[income_group]` | `tagging_cube[income_group]`, `quarterly_behavior[income_group]` |
| `dim_quarter[quarter_label]` | `quarterly_behavior[quarter_label]` |
| `dim_dataset[dataset]` | `ml_metrics_primary[dataset]`, `ml_confusion[dataset]`, `ml_threshold_sweep[dataset]`, `ml_calibration_bins[dataset]` |

- Do **not** relate `dim_city` directly to `tagging_cube` (city filters it through `dim_branch`); hide `tagging_cube[city]`.
- `label_transitions`, `model_comparison`, `drift_psi`, `ml_feature_importance` stay unrelated (standalone). The other `ml_*` tables are filtered through `dim_dataset`: **one dataset slicer must come from `dim_dataset[dataset]`**, otherwise the confusion matrix and the threshold chart add up all three datasets.
- Age and income labels start with a number (`1) <=30`), so alphabetical sorting is already in the right order. Sort `ml_calibration_bins[bin]` and `dim_quarter[quarter_label]` ascending; if needed use **Sort by column** with `quarter_order`.
- Hide key and helper columns from Report view (right-click -> Hide in report view).

## 4. Measures and theme
- Create the measures from [`dax_measures.md`](dax_measures.md) in a `_Measures` table.
- **View -> Themes -> Browse for themes** and choose [`finanku_theme.json`](finanku_theme.json) (blue = Data All, orange = Data Validasi, as in the project figures).
- Canvas: 16:9. Footer text box on every page with the text of the `Page Footer` measure.
- Add a **window slicer** (`dim_window[window_name]`, dropdown, single select, default "Data All (Q1-Q4)") on pages 2, 3 and 4, and sync it (**View -> Sync slicers**).

## 5. Pages
Layout grid for every page: title and slicers on the top row, KPI row, then two rows of charts, footer at the bottom. Add alt text and a descriptive title to every visual.

### Page 1: Executive overview
| Visual | Fields |
|---|---|
| 4 cards | `Customers`, `Tagged`, `Non-tagged`, `Tagging Rate` (window slicer selects the window; Customers is always 7,561) |
| Clustered column: tagging rate by window | Axis `dim_window[window_name]`; Values `Tagging Rate`; data labels on |
| Card pair | `Tagging Rate - Data All`, `Tagging Rate - Validasi`, `Tagging Rate Change (pp)` |
| Bar chart: customers by city | Axis `dim_city[city]`; Values `Customers` |
| Matrix: label changes | Rows `label_transitions[tag_in_all]`; Columns `tag_in_validasi`; Values `SUM(customers)` |
| Text box: key observations | See below |

Key observations (text box; every statement is an analytical result of this project, and the definitions are unconfirmed):
- 7,561 customers; tagging rate 26.7% in Data All and 35.8% in Data Validasi.
- 2,042 customers (27%) change tag between the two files; the change is not explained by observed behaviour.
- Customers without a credit card until the final quarter (611) are 100% tagged in Data All (66% in Data Validasi).
- The classification model reaches ROC-AUC 0.775 on held-out Data All customers but 0.570 on the shifted window.
- Unpaid Tagging has no official definition; findings are associations, not causes.

### Page 2: Customer demographics
| Visual | Fields |
|---|---|
| Column: age distribution | Axis `dim_age_group[age_group]`; Values `Customers` |
| Column: income distribution | Axis `dim_income_group[income_group]`; Values `Customers` |
| Column + error bars: tagging rate by age group | Axis `age_group`; Values `Tagging Rate`; Error bars: `Wilson Lower 95%` / `Wilson Upper 95%` (Format -> Error bars -> by measure) |
| Same for income group and for city | Axis `income_group` / `dim_city[city]` |
| Matrix heat map: customer segmentation | Rows `age_group`; Columns `income_group`; Values `Tagging Rate` with background colour scale (Cell elements) and `Customers` as tooltip |
| Slicers | window, city |

### Page 3: Customer behaviour
| Visual | Fields |
|---|---|
| Line chart: average balance by quarter | Axis `dim_quarter[quarter_label]`; Values `Avg Balance` |
| Line chart: average products | Same axis; `Avg Products` |
| Line chart: active-member rate | `Active-member Rate` |
| Line chart: credit-card ownership | `Credit-card Rate` |
| Column: zero-balance customers | `Zero-balance Rate` |
| Column: balance segmentation | Axis `segment_tagging[balance_tier]`; Values `Seg Customers`; second visual `Seg Tagging Rate` |
| Clustered column: behaviour comparison between windows | Axis `dim_window[window_name]`; Values `Avg Balance Start`, `Avg Balance End`, `Active Rate Start`, `Active Rate End`, `Balance Decreased %` (use separate small multiples for different scales) |
| Matrix: tagging by products at start | Rows `segment_tagging[products_at_start]`; Values `Seg Customers`, `Seg Tagging Rate` |

Add a subtitle: *Q5 exists only in the Data Validasi file; the Q4 to Q5 step shows a level shift in balance and activity.*

### Page 4: Branch performance
| Visual | Fields |
|---|---|
| Bar: customers by branch | Axis `dim_branch[branch_code]`; Values `Customers`; sort descending |
| Bar: tagging rate by branch | Axis `dim_branch[branch_code]`; Values `Tagging Rate`; error bars from the Wilson measures; reference line = `Overall Tagging Rate` (Analytics pane) |
| Matrix: branch comparison | Rows `dim_city[city]` > `dim_branch[branch_code]`; Values `Customers (selected window)`, `Tagged`, `Tagging Rate`, `Lift vs Overall`, `Branch Rate Rank`, `Small Group Flag` |
| Bar: city performance | Axis `dim_city[city]`; Values `Tagging Rate` |
| Column: customer concentration | Axis branch (sorted by customers); Values `% of Customers`; line `Cumulative % of Customers` |
| Slicers | window, city |

Right-click a branch -> **Drill through -> Branch detail** (see page 7).

### Page 5: Machine learning performance
Slicers: `dim_dataset[dataset]` (single select, default "Internal test (Data All)") and `model_comparison[feature_set]` (single select, default `no_card`).
| Visual | Fields |
|---|---|
| Cards (6) | `ROC-AUC`, `PR-AUC`, `Precision`, `Recall`, `F1 Score`, `Decision Threshold` |
| Clustered bar: model comparison | Axis `model_comparison[model]`; Legend `split` (filter to `internal_test` and `validasi_all`); Values `AUC (model comparison)` |
| Matrix: confusion matrix | Rows `ml_confusion[actual]`; Columns `predicted`; Values `Confusion Customers` (background colour scale) and `Confusion Row %` |
| Bar: feature importance | Axis `ml_feature_importance[feature]`; Values `auc_drop_mean` (top 8) |
| Line: threshold trade-off | Axis `ml_threshold_sweep[threshold]`; Values average of `precision`, `recall`, `f1`, `flagged_share` |
| Text box | *Primary model: decision tree, no card information, threshold 0.25 (chosen on training data under an illustrative cost assumption).* |

### Page 6: Validation and model monitoring
| Visual | Fields |
|---|---|
| Clustered column: target distribution | Axis `dim_window[window_name]`; Values `Tagging Rate` |
| Clustered column: internal test vs validation | Axis metric (`ml_metrics_primary[metric]` filtered to `roc_auc`, `precision`, `recall`, `f1`); Legend `dataset` |
| Combo: calibration | Axis `ml_calibration_bins[bin]`; Columns `Observed Rate`; Line `Mean Predicted`; dataset slicer |
| Bar: feature drift | Axis `drift_psi[feature]`; Values `psi`; Legend `drift_level`; constant lines at 0.10 and 0.25 |
| Matrix: label transitions | `label_transitions` as on page 1, with `Share Changed` card |
| Clustered column: behavioural comparison | `window_comparison` measures as on page 3 |
| Text box: model limitations | Same data, shifted window (not unseen customers); chronology and tag definition unconfirmed; 27% of tags change between files; the model is poorly calibrated on the shifted window (calibration slope 0.18); no claim about future credit default |

### Page 7 (hidden): Branch detail (drill-through)
- Page settings -> **Drill through**: add field `dim_branch[branch_code]`, keep all filters off.
- Visuals: cards (`Customers (selected window)`, `Tagged`, `Tagging Rate`, `Wilson Lower 95%`, `Wilson Upper 95%`), a heat-map matrix `age_group` x `income_group` with `Tagging Rate` and `Customers`, and a back button.

### Navigation
**Insert -> Buttons -> Navigator -> Page navigator**; place it on the left or top of every visible page.

## 6. Quality checks (do these before taking screenshots)
Reconcile the dashboard with the analytical results. Use a table visual or hover tooltips:
| Check | Expected value |
|---|---|
| Customers | 7,561 |
| Tagged (Data All / Data Validasi) | 2,019 / 2,709 |
| Tagging rate | 26.70% / 35.83% |
| Customers whose tag changes | 2,042 |
| Average balance by quarter Q1..Q5 (Rp million) | 53.17, 53.24, 53.29, 53.34, 58.49 |
| Zero-balance rate Q1..Q5 | 34.8%, 26.4%, 20.5%, 15.4%, 15.4% |
| Average products Q1..Q5 | 1.52, 1.60, 1.69, 1.78, 1.92 |
| Active-member rate Q1..Q5 | 50.4%, 52.3%, 54.6%, 58.1%, 45.9% |
| Credit-card rate Q1..Q5 | 91.9%, 91.9%, 91.9%, 100%, 100% |
| ROC-AUC internal test / Validasi | 0.775 / 0.570 |
| Recall at threshold 0.25, internal / Validasi | 0.651 / 0.341 |
| Precision at threshold 0.25, internal / Validasi | 0.490 / 0.429 |
| Branch 1003 tagging rate in Data All / branch 1022 in Data Validasi | 19.2% / 39.6% |

Also verify: window slicer changes the numbers; rates are never summed or averaged across rows; no visual shows a customer identifier; every page has the footer text; the percentages are not 100x too large or small (locale problem, see section 2).
Optional cross-check: `python scripts/export_dashboard_data.py --check-sql` compares totals with the PostgreSQL views.

## 7. Privacy, files and publishing
- The model only contains aggregated tables (no `customer_id`, no predictions), asserted by the export script.
- `dashboard/data/*.csv` is git-ignored. Save the report as `dashboard/finanku_customer_risk_dashboard.pbix`.
  A `.pbix` embeds the loaded data; it is aggregate-only, but the default `.gitignore` excludes `*.pbix`. To publish it deliberately, add `!dashboard/finanku_customer_risk_dashboard.pbix` below the `*.pbix` line.
- **Do not use "Publish to web"** for this data. Share screenshots (`dashboard/screenshots/page1_executive_overview.png`, ... ) and optionally a PDF (**File -> Export -> PDF**).
- Footer on every page: *Data: MySkill case-study dataset (aggregated). Unpaid Tagging definition not provided; results are associations, not causes.*

## 8. Common problems
| Problem | Cause and fix |
|---|---|
| Rates look 10,000x too large, or decimals are wrong | Locale: reload with culture `en-US` (section 2) |
| Branch relationship fails or all blanks | `branch_code` is text in one table and number in the other: set both to Text |
| Customers show 15,122 instead of 7,561 | You summed both windows: use the `Customers` measure |
| Blank visuals after filtering | Check relationship directions and that slicers are not set to a window/dataset with no rows |
| `RANKX` or cumulative measure shows odd values | Check the visual has `branch_code` on the axis and the window slicer set to a single window |
| Dataset slicer shows several datasets and metrics add up | Make it single-select |
| Confusion matrix total is 10,587 instead of 1,513 / 7,561 | The slicer is not connected to `ml_confusion` / `ml_threshold_sweep`: use `dim_dataset[dataset]` and the relationships in section 3 |
