# Dashboard (Power BI)

Status: complete. The six-page dashboard was built in Power BI Desktop from the aggregated tables exported by `scripts/export_dashboard_data.py`; screenshots are in `screenshots/`.

## Contents
| File | Purpose |
|---|---|
| [`POWERBI_BUILD_GUIDE.md`](POWERBI_BUILD_GUIDE.md) | Step-by-step guide: data load (Power Query), data model, six pages, interactions, quality checks |
| [`dax_measures.md`](dax_measures.md) | All DAX measures used by the report |
| [`finanku_theme.json`](finanku_theme.json) | Power BI theme (colours consistent with the project figures) |
| `screenshots/` | `page1_executive_overview.png`, `page2_demographics.png`, `page3_customer_behavior.png`, `page4_branch_performance.png`, `page5_ml_performance.png`, `page6_validation_monitoring.png` |
| `data/` | Aggregated CSV tables for Power BI (generated locally, git-ignored) |

## Data preparation
```bash
python scripts/export_dashboard_data.py            # writes aggregated tables to dashboard/data/
python scripts/export_dashboard_data.py --check-sql  # optional: compare totals with the PostgreSQL views
```
The script reconciles the exported tables with the source files (7,561 customers; 2,019 and 2,709 tagged; 2,042 label changes) and asserts that
no customer identifier or customer-level prediction is exported.

## Data source and notice
- Data: MySkill, course *Data Analysis*, project *Prediction Model* (May 9, 2024), shown only as **aggregated** figures.
  Independent portfolio project, not affiliated with or endorsed by MySkill.
- The dashboard uses aggregated tables and aggregate model metrics only. It contains no customer identifiers and no customer-level predictions.
- The Power BI file (`.pbix`) is git-ignored by default, because a `.pbix` embeds the loaded data. Screenshots are published instead.
- Footer text on every page: *Data: MySkill case-study dataset (aggregated). Unpaid Tagging definition not provided; results are associations, not causes.*
- Monetary values are in Indonesian Rupiah (IDR); "M" in labels means million Rupiah.
