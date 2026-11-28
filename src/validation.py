"""Helpers for Phase 7: drift measures, calibration diagnostics, substitution analysis, rate decomposition.

All functions are descriptive. None of them fits or tunes anything on Data Validasi labels.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats


def psi(expected, actual, n_bins: int = 10) -> float:
    """Population Stability Index of `actual` versus `expected` (reference = Data All).
    Rule of thumb: < 0.10 small shift, 0.10-0.25 moderate, > 0.25 large. Bins come from the reference quantiles;
    variables with few distinct values use those values as categories."""
    expected, actual = pd.Series(expected).dropna(), pd.Series(actual).dropna()
    if expected.nunique() <= n_bins:
        cats = sorted(set(expected) | set(actual))
        e = expected.value_counts(normalize=True).reindex(cats).fillna(0).to_numpy()
        a = actual.value_counts(normalize=True).reindex(cats).fillna(0).to_numpy()
    else:
        edges = np.unique(np.quantile(expected, np.linspace(0, 1, n_bins + 1)))
        edges[0], edges[-1] = -np.inf, np.inf
        e = np.histogram(expected, edges)[0] / len(expected)
        a = np.histogram(actual, edges)[0] / len(actual)
    e, a = np.clip(e, 1e-4, None), np.clip(a, 1e-4, None)
    return float(np.sum((a - e) * np.log(a / e)))


def drift_table(F_ref: pd.DataFrame, F_new: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    """Per-feature shift between two windows of the SAME customers: means, standardized mean difference,
    Kolmogorov-Smirnov statistic and PSI. (Customers are identical, so these are within-customer changes between windows.)"""
    rows = []
    for f in features:
        a, b = F_ref[f].dropna().astype(float), F_new[f].dropna().astype(float)
        pooled = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
        rows.append({"feature": f, "mean_all": a.mean(), "mean_validasi": b.mean(),
                     "std_mean_diff": (b.mean() - a.mean()) / pooled if pooled > 0 else 0.0,
                     "ks_stat": stats.ks_2samp(a, b).statistic, "psi": psi(a, b)})
    return pd.DataFrame(rows).sort_values("psi", ascending=False).reset_index(drop=True)


def calibration_intercept_slope(y_true, proba) -> dict:
    """Logistic recalibration diagnostics: regress the outcome on logit(p).
    Slope 1 and intercept 0 mean perfect calibration. Slope < 1: predictions too extreme; calibration-in-the-large > 0:
    the model under-predicts on average. Diagnostic only: nothing is refitted."""
    p = np.clip(np.asarray(proba, dtype=float), 1e-4, 1 - 1e-4)
    z = np.log(p / (1 - p))
    y = np.asarray(y_true)
    m = sm.Logit(y, sm.add_constant(z)).fit(disp=0)
    ci = m.conf_int()
    off = sm.GLM(y, np.ones((len(z), 1)), family=sm.families.Binomial(), offset=z).fit()
    return {"slope": float(m.params[1]), "slope_low": float(ci[1][0]), "slope_high": float(ci[1][1]),
            "calibration_in_the_large": float(off.params[0]),
            "mean_predicted": float(p.mean()), "observed_rate": float(y.mean())}


def feature_substitution(pipeline, X_base: pd.DataFrame, X_other: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    """For each feature: replace it in the base window by the same customers' value in the other window (everything else
    unchanged) and measure the change in mean predicted probability. Shows which feature shifts move the predictions."""
    base = pipeline.predict_proba(X_base[features])[:, 1]
    rows = []
    for f in features:
        X = X_base[features].copy()
        X[f] = X_other.loc[X.index, f].to_numpy()
        p = pipeline.predict_proba(X)[:, 1]
        rows.append({"feature_replaced": f, "mean_pred_change": float(p.mean() - base.mean()),
                     "share_of_customers_whose_prediction_changes": float(np.mean(~np.isclose(p, base)))})
    return pd.DataFrame(rows).sort_values("mean_pred_change", key=abs, ascending=False).reset_index(drop=True)


def rate_decomposition(share_a, rate_a, share_b, rate_b) -> pd.DataFrame:
    """Kitagawa decomposition of the change in an overall rate into a mix effect (group shares change) and a
    rate effect (within-group rates change). Inputs are Series indexed by group."""
    idx = share_a.index.union(share_b.index)
    sa, sb = share_a.reindex(idx).fillna(0), share_b.reindex(idx).fillna(0)
    ra, rb = rate_a.reindex(idx).fillna(0), rate_b.reindex(idx).fillna(0)
    out = pd.DataFrame({"share_a": sa, "share_b": sb, "rate_a": ra, "rate_b": rb,
                        "mix_effect": (sb - sa) * (ra + rb) / 2, "rate_effect": (rb - ra) * (sa + sb) / 2})
    out["total"] = out["mix_effect"] + out["rate_effect"]
    return out
