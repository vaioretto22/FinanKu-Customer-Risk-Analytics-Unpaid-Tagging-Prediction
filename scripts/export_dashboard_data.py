"""Export AGGREGATED tables for the Power BI dashboard (Phase 8).

Run from the project root:   python scripts/export_dashboard_data.py
Optional SQL cross-check:     python scripts/export_dashboard_data.py --check-sql

Reads the two raw CSV files (data/raw/) and the Phase 6 model artefact (models/final_model_no_card.joblib; if it is missing the
same primary model is refitted with the same split, seed and rule). Writes CSV files to dashboard/data/.

Privacy by design: every exported table is aggregated. No customer_id and no customer-level prediction is written
(asserted at the end). dashboard/data/ is git-ignored.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import joblib
from sklearn.inspection import permutation_importance
from sklearn.model_selection import train_test_split

from src.preprocessing import load_clean, ID_COL, TARGET
from src.feature_engineering import build_features, WINDOW_ALL, WINDOW_VALIDASI, get_feature_set
from src.modeling import RANDOM_STATE, tune_model, out_of_fold_proba
from src.evaluation import evaluate, threshold_metrics, threshold_sweep, fbeta_column
from src.eda import fit_balance_cutpoints, balance_tier
from src.validation import drift_table

OUT = ROOT / "dashboard" / "data"
WINDOWS = {1: ("Data All (Q1-Q4)", "Q1", "Q4"), 2: ("Data Validasi (Q2-Q5)", "Q2", "Q5")}


# ---------- grouping rules (same bands as the SQL functions fn_age_group / fn_income_group) ----------
def age_group(age: pd.Series) -> pd.Series:
    return pd.Series(np.select([age <= 30, age <= 40, age <= 50, age <= 60],
                                ["1) <=30", "2) 31-40", "3) 41-50", "4) 51-60"], default="5) >60"), index=age.index)


def income_group(inc: pd.Series) -> pd.Series:
    return pd.Series(np.select([inc == 0, inc <= 18e6, inc <= 23e6, inc <= 30e6],
                                ["1) Zero", "2) <=18M", "3) 18-23M", "4) 23-30M"], default="5) >30M"), index=inc.index)


def save(df: pd.DataFrame, name: str, written: dict) -> None:
    df.to_csv(OUT / f"{name}.csv", index=False)
    written[name] = len(df)


def main(check_sql: bool) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    written: dict[str, int] = {}

    clean_all = load_clean(ROOT / "data/raw/finanku_data_all.csv")
    clean_val = load_clean(ROOT / "data/raw/finanku_data_validasi.csv")
    FA, FV = build_features(clean_all, WINDOW_ALL), build_features(clean_val, WINDOW_VALIDASI)
    yA, yV = clean_all.set_index(ID_COL)[TARGET], clean_val.set_index(ID_COL)[TARGET]

    # ---------------- profile and labels per window ----------------
    prof = clean_all.set_index(ID_COL)[["branch_code", "city", "age", "income_measure"]].copy()
    prof["age_group"], prof["income_group"] = age_group(prof["age"]), income_group(prof["income_measure"])

    # 1) tagging cube (mirrors vw_tagging_cube)
    cube = []
    for wid, y in [(1, yA), (2, yV)]:
        d = prof.join(y.rename("tag"))
        g = d.groupby(["city", "branch_code", "age_group", "income_group"]).agg(customers=("tag", "size"), tagged=("tag", "sum")).reset_index()
        g.insert(0, "window_name", WINDOWS[wid][0]); g.insert(0, "window_id", wid)
        cube.append(g)
    cube = pd.concat(cube, ignore_index=True)
    save(cube, "tagging_cube", written)

    # 2) quarterly behaviour (mirrors vw_quarterly_behavior); Q1-Q4 from Data All, Q5 from Data Validasi
    parts = []
    for q, df in [("q1", clean_all), ("q2", clean_all), ("q3", clean_all), ("q4", clean_all), ("q5", clean_val)]:
        d = df.set_index(ID_COL)
        parts.append(pd.DataFrame({"quarter_label": q.upper(), "balance": d[f"balance_{q}"], "products": d[f"num_products_{q}"],
                                   "card": d[f"has_credit_card_{q}"], "active": d[f"active_member_{q}"]}).join(prof[["city", "age_group", "income_group"]]))
    long = pd.concat(parts)
    qb = long.assign(zero=(long.balance == 0).astype(int)).groupby(["quarter_label", "city", "age_group", "income_group"]).agg(
        customers=("balance", "size"), total_balance=("balance", "sum"), zero_balance_customers=("zero", "sum"),
        total_products=("products", "sum"), active_customers=("active", "sum"), card_customers=("card", "sum")).reset_index()
    save(qb, "quarterly_behavior", written)

    # 3) window comparison (start vs end of each window; mirrors vw_window_comparison)
    wc = []
    for wid, (name, qs, qe) in WINDOWS.items():
        s = long[long.quarter_label == qs]; e = long[long.quarter_label == qe].loc[s.index]
        wc.append({"window_id": wid, "window_name": name, "starting_quarter": qs, "ending_quarter": qe, "customers": len(s),
                   "balance_start_total": s.balance.sum(), "balance_end_total": e.balance.sum(),
                   "products_start_total": int(s.products.sum()), "products_end_total": int(e.products.sum()),
                   "active_start_customers": int(s.active.sum()), "active_end_customers": int(e.active.sum()),
                   "zero_balance_start_customers": int((s.balance == 0).sum()), "zero_balance_end_customers": int((e.balance == 0).sum()),
                   "balance_decreased_customers": int((e.balance < s.balance).sum())})
    save(pd.DataFrame(wc), "window_comparison", written)

    # 4) label transitions
    tr = pd.crosstab(yA.rename("tag_in_all"), yV.rename("tag_in_validasi")).stack().rename("customers").reset_index()
    tr["change_status"] = np.where(tr.tag_in_all == tr.tag_in_validasi, "Unchanged", "Changed")
    save(tr, "label_transitions", written)

    # 5) segment tagging: product count, balance tier, activity and card status at the START of each window
    cuts = fit_balance_cutpoints(FA)                      # balance tiers fitted on Data All, applied to both windows
    seg = []
    for wid, F, y in [(1, FA, yA), (2, FV, yV)]:
        d = pd.DataFrame({"products_at_start": F.products_start.clip(upper=3).astype(int).astype(str).replace({"3": "3+"}),
                          "balance_tier": pd.Series(balance_tier(F, cuts), index=F.index).astype(str).map(
                              {"No balance": "1) No balance", "Low": "2) Low", "Mid": "3) Mid", "High": "4) High"}),
                          "active_at_start": F.active_start.map({0: "Inactive", 1: "Active"}),
                          "card_at_start": F.card_start.map({0: "No card at start", 1: "Card at start"}), "tag": y})
        g = d.groupby(["products_at_start", "balance_tier", "active_at_start", "card_at_start"]).agg(customers=("tag", "size"), tagged=("tag", "sum")).reset_index()
        g.insert(0, "window_name", WINDOWS[wid][0]); g.insert(0, "window_id", wid)
        seg.append(g)
    save(pd.concat(seg, ignore_index=True), "segment_tagging", written)

    # ---------------- dimension tables ----------------
    save(pd.DataFrame([{"window_id": k, "window_name": v[0], "starting_quarter": v[1], "ending_quarter": v[2]} for k, v in WINDOWS.items()]), "dim_window", written)
    save(prof[["branch_code", "city"]].drop_duplicates().sort_values("branch_code"), "dim_branch", written)
    save(pd.DataFrame({"city": sorted(prof.city.unique())}), "dim_city", written)
    save(pd.DataFrame({"age_group": sorted(prof.age_group.unique())}), "dim_age_group", written)
    save(pd.DataFrame({"income_group": sorted(prof.income_group.unique())}), "dim_income_group", written)
    save(pd.DataFrame({"quarter_label": ["Q1", "Q2", "Q3", "Q4", "Q5"], "quarter_order": [1, 2, 3, 4, 5]}), "dim_quarter", written)

    # ---------------- machine learning and validation tables (primary model: decision tree, no_card) ----------------
    X_train, X_test, y_train, y_test = train_test_split(FA, yA, test_size=0.2, stratify=yA, random_state=RANDOM_STATE)
    feats = get_feature_set("no_card")
    art_path = ROOT / "models" / "final_model_no_card.joblib"
    if art_path.exists():
        art = joblib.load(art_path); pipe, thr = art["pipeline"], float(art["threshold"])
        print("Using Phase 6 artefact, threshold", thr)
    else:
        pipe = tune_model("Decision tree", X_train, y_train, feats).best_estimator_
        oof = out_of_fold_proba(pipe, X_train, y_train, feats)
        sw = threshold_sweep(y_train, oof); sw["f2"] = fbeta_column(sw, 2.0)
        thr = float(sw[sw.flagged_share <= 0.40].sort_values("f2").iloc[-1]["threshold"])
        print("No artefact found: primary model refitted, threshold", thr)

    test_ids = X_test.index
    p_int = pipe.predict_proba(X_test[feats])[:, 1]
    p_val = pd.Series(pipe.predict_proba(FV[feats])[:, 1], index=FV.index)
    sets = {"Internal test (Data All)": (y_test, p_int),
            "Data Validasi (all customers)": (yV, p_val.values),
            "Data Validasi (hold-out customers)": (yV.loc[test_ids], p_val.loc[test_ids].values)}

    metrics, conf, sweeps, calib = [], [], [], []
    for name, (y, p) in sets.items():
        m = evaluate(y, p, thr)
        for k in ["prevalence", "roc_auc", "pr_auc", "brier", "ece", "accuracy", "precision", "recall", "specificity", "f1", "balanced_accuracy", "flagged_share"]:
            metrics.append({"dataset": name, "metric": k, "value": float(m[k])})
        metrics.append({"dataset": name, "metric": "threshold", "value": float(thr)})
        for (a, pr), key in [(("Non-tagged", "Predicted non-tagged"), "tn"), (("Non-tagged", "Predicted tagged"), "fp"),
                             (("Tagged", "Predicted non-tagged"), "fn"), (("Tagged", "Predicted tagged"), "tp")]:
            conf.append({"dataset": name, "actual": a, "predicted": pr, "customers": int(m[key])})
        sw = threshold_sweep(y, p)[["threshold", "precision", "recall", "f1", "flagged_share"]]
        sw.insert(0, "dataset", name); sweeps.append(sw)
        d = pd.DataFrame({"y": np.asarray(y), "p": p}); d["bin"] = pd.qcut(d.p.rank(method="first"), 10, labels=False) + 1
        cb = d.groupby("bin").agg(mean_predicted=("p", "mean"), observed_rate=("y", "mean"), customers=("y", "size")).reset_index()
        cb.insert(0, "dataset", name); calib.append(cb)
    save(pd.DataFrame(metrics), "ml_metrics_primary", written)
    save(pd.DataFrame({"dataset": list(sets.keys())}), "dim_dataset", written)     # shared slicer table for all ml_* tables
    save(pd.DataFrame(conf), "ml_confusion", written)
    save(pd.concat(sweeps, ignore_index=True), "ml_threshold_sweep", written)
    save(pd.concat(calib, ignore_index=True), "ml_calibration_bins", written)

    pi = permutation_importance(pipe, X_test[feats], y_test, scoring="roc_auc", n_repeats=20, random_state=RANDOM_STATE, n_jobs=-1)
    save(pd.DataFrame({"feature": feats, "auc_drop_mean": pi.importances_mean, "auc_drop_std": pi.importances_std}).sort_values("auc_drop_mean", ascending=False), "ml_feature_importance", written)

    num = [f for f in feats if f not in ("city", "branch_code")]
    dr = drift_table(FA, FV, num)
    dr["drift_level"] = np.select([dr.psi > 0.25, dr.psi > 0.10], ["Large (>0.25)", "Moderate (0.10-0.25)"], default="Small (<0.10)")
    save(dr, "drift_psi", written)

    mc = ROOT / "reports" / "model_comparison.csv"
    if mc.exists():
        shutil.copy(mc, OUT / "model_comparison.csv"); written["model_comparison"] = len(pd.read_csv(mc))
    else:
        print("WARNING: reports/model_comparison.csv not found (run notebook 06 first); page 5/6 model comparison will be empty.")

    # ---------------- checks ----------------
    tot = cube.groupby("window_id").agg(c=("customers", "sum"), t=("tagged", "sum"))
    assert tot.loc[1, "c"] == tot.loc[2, "c"] == len(clean_all) == len(clean_val)
    assert tot.loc[1, "t"] == int(yA.sum()) and tot.loc[2, "t"] == int(yV.sum())
    assert qb.groupby("quarter_label").customers.sum().eq(len(clean_all)).all()
    assert tr.customers.sum() == len(clean_all) and tr.loc[tr.change_status == "Changed", "customers"].sum() == int((yA != yV).sum())
    for f in OUT.glob("*.csv"):
        cols = [c.lower() for c in pd.read_csv(f, nrows=1).columns]
        assert "customer_id" not in cols and not any("prediction" in c for c in cols), f"identifier or prediction column in {f.name}"
    print(f"\nReconciliation OK: {int(tot.loc[1,'c']):,} customers; tagged {int(tot.loc[1,'t']):,} / {int(tot.loc[2,'t']):,}; "
          f"label changes {int((yA != yV).sum()):,}. No identifier columns exported.")

    if check_sql:
        from src.db import run_query
        v = run_query("SELECT window_id, SUM(customers) AS customers, SUM(tagged) AS tagged FROM vw_tagging_cube GROUP BY window_id ORDER BY 1")
        ok = all(int(r.customers) == int(tot.loc[int(r.window_id), "c"]) and int(r.tagged) == int(tot.loc[int(r.window_id), "t"]) for r in v.itertuples())
        n_view = int(run_query("SELECT COUNT(*) AS n FROM vw_tagging_cube").iloc[0, 0])
        print("SQL cross-check (vw_tagging_cube totals):", "MATCH" if ok else "MISMATCH", "| cube rows exported:", len(cube), "| view rows:", n_view)

    print("\nFiles written to dashboard/data/:")
    for k, n in written.items():
        print(f"  {k:24s} {n:>6,} rows")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check-sql", action="store_true", help="also compare totals with the PostgreSQL views (needs .env and a running database)")
    main(ap.parse_args().check_sql)
