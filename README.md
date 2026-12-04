# FinanKu Customer Risk Analytics & Unpaid Tagging Prediction

End-to-end banking analytics portfolio project: data audit, feature engineering, exploratory analysis,
SQL (PostgreSQL), statistical analysis, machine learning classification, shifted-window validation,
Power BI dashboard and business report.

> **Status: Phase 9 complete, Phase 10 (final audit and publication) next.**
> SQL scripts were executed locally and validated on 2026-11-28 (see [`sql/README.md`](sql/README.md)).

## Project status
| Phase | Topic | Status |
|---|---|---|
| 0 | Planning and environment | Done |
| 1 | Data audit and quality assessment | Done |
| 2 | Cleaning and feature engineering | Done |
| 3 | Exploratory data analysis | Done |
| 4 | SQL database (PostgreSQL) | Done, executed locally |
| 5 | Statistical analysis | Done |
| 6 | Machine learning | Done |
| 7 | Validation and robustness | Done |
| 8 | Power BI dashboard | Done |
| 9 | Business report | Done |
| 10 | Final repository audit | Pending |

## Business problem
Financial institutions need to understand customer behavior, monitor customer segments and identify patterns
associated with the Unpaid Tagging indicator. This project studies customer demographics and quarterly banking behavior,
and evaluates whether machine learning can classify the **Unpaid Tagging** indicator on a shifted observation window.

**Important:** the definition of Unpaid Tagging has not been provided. The project uses the neutral terms
*tagged* (= 1) and *non-tagged* (= 0) and does not interpret the indicator as loan default or delinquency.
Results describe statistical associations, not causal relationships.

## Business questions
1. Which customer segments (city, branch, age, income) show higher tagging rates?
2. How do balances, product ownership and activity evolve across quarters?
3. How are these behaviors associated with tagging?
4. Can a model classify the tag reliably, and at what operational trade-off?
5. How does the model behave on the shifted window (Q2-Q5)?

## Dataset (not included in this repository)
| Dataset | Window | Rows | Columns |
|---|---|---|---|
| Data All (development) | Q1-Q4 | 7,561 | 22 |
| Data Validasi (shifted window) | Q2-Q5 | 7,561 | 22 |

Both files describe the **same customers**. Q2-Q4 observations are identical across files; the Unpaid Tagging labels
differ. The validation is therefore a *shifted-window evaluation of the same population*, not validation on unseen customers.

**Data provenance.** The dataset was provided by [MySkill](https://myskill.id) in the course *Data Analysis*, project
*Prediction Model* (May 9, 2024), as a course assignment, with permission to use it in a public portfolio. The original files are
**not included** in this repository (see [`data/README.md`](data/README.md)). No official data dictionary was provided, so all variable
definitions are working assumptions documented in [`reports/assumptions_and_limitations.md`](reports/assumptions_and_limitations.md).
The calendar meaning of Q1-Q5 is unknown.

**Currency and units.** All monetary values (income and balances) are in **Indonesian Rupiah (IDR)**; "M" in band labels and figures means million Rupiah. The label *Avg. Annual Income/Month* does not state whether income is an annual or a monthly average, so income is analysed through bands and ranks.

## Terminology
| Term | Meaning in this project |
|---|---|
| **Unpaid Tagging** | Name of the binary indicator in the data (column `unpaid_tagging`). No official definition was provided, so it is **not** interpreted as default, delinquency or any other credit event. |
| **tag** | Short form for a customer's Unpaid Tagging value in one observation window. |
| **tagged / non-tagged** | Customers with Unpaid Tagging = 1 / = 0. |
| **tagging rate** | Share of customers that are tagged, in a group or a window. |
| **label** | The tag when it is used as the target of a model or compared between the two files (for example "label change"). |
| **Data All / Data Validasi** | The two files: Q1-Q4 (development window) and Q2-Q5 (shifted window). |
| **Rp, M** | Indonesian Rupiah; "M" in band labels and figures means million Rupiah (for example `<=18M` = up to Rp 18 million). |

## Tools
Python (pandas, NumPy, scikit-learn, statsmodels, SciPy, matplotlib, seaborn), PostgreSQL, SQLAlchemy, Power BI, Git/GitHub.

## Workflow
Audit -> Cleaning and feature engineering -> EDA -> SQL -> Statistics -> ML -> Shifted-window validation -> Power BI -> Report.

## Data quality findings (aggregate only)
- No missing values, no duplicated Customer IDs; identical customer population and ordering in both files.
- Tagging rate: 26.70% (Data All) vs 35.83% (Data Validasi). **2,042 customers have a different label between files**
  (1,366 non-tagged to tagged, 676 tagged to non-tagged).
- Credit-card indicator is identical for Q1-Q3 and equals 1 for every customer from Q4 (constant in Q4 and Q5).
- 251 customers have zero income; zero balances decline from Q1 to Q4.
- Number of products never decreases between consecutive quarters; Q5 reaches up to 7 products.
- Q5 differs from Q1-Q4: mean balance rises by 9.66% from Q4 to Q5 (previously about 0.1% per quarter), every balance
  change from Q4 to Q5 is an increase, and the active-member rate falls from 58.1% to 45.9%.

## Key analytical findings so far
All findings are descriptive associations; variable definitions are unconfirmed.
- **Customers without a credit card until the final quarter (611, 8.1% of customers) are 100% tagged in Data All**
  (66.0% in Data Validasi) and make up 30.3% of tagged customers. This may indicate a definitional link or leakage and is
  handled explicitly: models will be compared with and without card information.
- Tagging rate by number of products is non-linear (Data All: 34.9% for 1 product, 16.9% for 2, 27.8% for 3, 58.5% for 4).
- Customers with no or low balance have lower tagging rates (about 19-21%) than those with mid or high balances (about 31-32%).
- Age, income band and city show almost no association with tagging; branch differences are weak (1 of 18 branches has an
  interval excluding the overall rate in each window).
- Associations are clearly weaker in Data Validasi than in Data All (see Model performance).
- Customers whose label changed between windows look similar, on the observed features, to those whose label did not change.
- Statistical tests (Phase 5, Holm-adjusted, with effect sizes): card status, product count and (in Data All) balance tier are associated with the tag;
  age, income band, city and branch are not. Most associations are much weaker in Data Validasi. A linear logistic regression fits poorly
  (McFadden R2 about 0.06 in Data All, 0.004 in Data Validasi), because relationships are non-linear.

## Model performance
Primary model: decision tree (depth 4) on features without credit-card information, trained on Data All (Q1-Q4), decision threshold 0.25
(chosen on out-of-fold training predictions under a stated, illustrative assumption). Data Validasi was not used for training or tuning.

| | Internal test (Data All) | Data Validasi (shifted window Q2-Q5) |
|---|---|---|
| Tagging rate | 26.7% | 35.8% |
| ROC-AUC | 0.775 | 0.570 |
| Recall / precision at threshold 0.25 | 0.651 / 0.490 | 0.341 / 0.429 |
| Calibration slope (ideal 1) | 1.06 | 0.18 |

- The model ranks customers well on held-out Data All customers (AUC 0.775; logistic regression only 0.630) but **does not hold up on the shifted window**
  (AUC 0.570, recall roughly halved, probabilities badly calibrated). All model types lose a similar amount.
- The main cause is the **change of labels** between the two files (27% of customers change tag, unrelated to observed behaviour: a simulation with random label flips
  reproduces the observed AUC), not a drift of the features the model uses.
- The strongest signal in Data All is the number of products in the first quarter; features defined relative to the window start are fragile when the window shifts.

Details: [`reports/ml_findings.md`](reports/ml_findings.md) and [`reports/validation_results.md`](reports/validation_results.md).
The validation is a shifted-window evaluation of the **same customers**, not of unseen customers, and makes no claim about future credit default.

## Dashboard preview
Six-page Power BI dashboard built only from **aggregated tables** (no customer identifiers, no customer-level predictions). Build materials: [`dashboard/`](dashboard/).

| Page | Preview |
|---|---|
| 1. Executive overview | ![Executive overview](dashboard/screenshots/page1_executive_overview.png) |
| 2. Customer demographics | ![Customer demographics](dashboard/screenshots/page2_demographics.png) |
| 3. Customer behavior | ![Customer behavior](dashboard/screenshots/page3_customer_behavior.png) |
| 4. Branch performance | ![Branch performance](dashboard/screenshots/page4_branch_performance.png) |
| 5. Machine learning performance | ![Machine learning performance](dashboard/screenshots/page5_ml_performance.png) |
| 6. Validation and model monitoring | ![Validation and model monitoring](dashboard/screenshots/page6_validation_monitoring.png) |

The `.pbix` file is not committed (a `.pbix` embeds the loaded data); screenshots are published instead. Footer on every page: *Data: MySkill case-study dataset (aggregated). Unpaid Tagging definition not provided; results are associations, not causes.*

## Final report
The business research report (18 sections, with evidence labels separating facts, associations, model results, interpretation and recommendations) is in
[`reports/final_report.pdf`](reports/final_report.pdf) and [`reports/final_report.md`](reports/final_report.md).

## Repository structure
```
README.md
LICENSE               MIT license for the code (data not covered)
requirements.txt
.gitignore
.env.example          template only; real credentials stay in a local .env
check_env.py          verifies the Python environment
check_db.py           verifies PostgreSQL connection and SQL vs CSV totals
data/                 README.md only; raw / processed data are git-ignored
notebooks/            01 audit, 02 cleaning and features, 03 EDA, 04 statistics, 05 machine learning, 06 validation
src/                  preprocessing, feature_engineering, eda, stats_utils, modeling, evaluation, validation, db
sql/                  PostgreSQL scripts, schema documentation, sql/README.md
scripts/              export_dashboard_data.py (aggregated tables for Power BI)
figures/              EDA charts (aggregate only)
reports/              data quality report, data dictionary, EDA, statistical, ML and validation findings, model comparison, assumptions and limitations, final report (md, pdf)
dashboard/            Power BI build guide, DAX measures, theme, screenshots (aggregated data only)
models/               saved models (git-ignored)
```

## Installation
```bash
git clone https://github.com/vaioretto22/FinanKu-Customer-Risk-Analytics-Unpaid-Tagging-Prediction.git
cd FinanKu-Customer-Risk-Analytics-Unpaid-Tagging-Prediction
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python check_env.py
```

## Running the project
1. Place the confidential CSV files locally as `data/raw/finanku_data_all.csv` and
   `data/raw/finanku_data_validasi.csv` (they are never committed).
2. Run the notebooks in `notebooks/` in numeric order (VS Code or Jupyter, kernel: `.venv`). Notebook 05 trains the models (a few minutes) and saves them locally in `models/` (git-ignored); notebook 06 reuses them.

## SQL database setup
1. Install PostgreSQL and create a database: `CREATE DATABASE finanku;`
2. Copy `.env.example` to `.env` and fill in your credentials (this file is git-ignored).
3. From the project root run, in order: `sql/01_create_tables.sql`, `02_import_data.sql`, `03_data_validation.sql`,
   `05_create_views.sql` (e.g. `psql -U postgres -d finanku -f sql/01_create_tables.sql`).
4. Verify with `python check_db.py`.

Details, expected results and the local execution log: [`sql/README.md`](sql/README.md).

## Dashboard data (Power BI)
```bash
python scripts/export_dashboard_data.py            # aggregated tables to dashboard/data/ (git-ignored)
python scripts/export_dashboard_data.py --check-sql  # optional: compare totals with the PostgreSQL views
```
The script reconciles the exported tables with the source files and asserts that no customer identifier or customer-level prediction is exported.
Step-by-step build instructions: [`dashboard/POWERBI_BUILD_GUIDE.md`](dashboard/POWERBI_BUILD_GUIDE.md).

## Acknowledgements and disclaimer
Dataset and case context: MySkill, course *Data Analysis*, project *Prediction Model* (May 9, 2024).
This is an independent portfolio project. It is not affiliated with, endorsed by or produced on behalf of MySkill.
All analysis, code and interpretations are my own. The dataset is a course case-study dataset; no claim is made that it
represents the data of a real financial institution.

## License
The code in this repository is released under the [MIT License](LICENSE). The dataset is **not** covered by this license and
remains the property of its provider.

## Limitations
- The definitions of Unpaid Tagging and ActiveMember are not formally defined. Monetary values are in Indonesian Rupiah (IDR); whether income is an annual or a monthly average is not stated.
- Q1-Q5 are not linked to calendar dates.
- Same-customer shifted-window validation is not independent unseen-customer validation.
- The tag is not stable across windows (2,042 labels differ), and the data may be constructed for teaching.
- Findings are associations, not causal claims, and do not support claims about future credit default.

See [`reports/assumptions_and_limitations.md`](reports/assumptions_and_limitations.md).

## Data confidentiality statement
The original files are treated as confidential customer-level financial data. No raw data, customer identifiers,
customer-level predictions, credentials or embedded-data Power BI files are committed. Any public demo data will be
clearly labeled synthetic.
