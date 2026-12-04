"""Helpers for exploratory data analysis (Phase 3).

All tables show group size next to the tagging rate, and rates carry a Wilson 95% CI so that
small groups (e.g. a single branch with ~200 customers) are not over-interpreted.
Everything here is descriptive: associations, not causes.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

PALETTE = {"All": "#2E5E8C", "Validasi": "#D97B29"}


# ---------- statistics ----------
def wilson_ci(k, n, z: float = 1.96):
    """Wilson score interval for a proportion (works for small n / extreme rates)."""
    k, n = np.asarray(k, dtype=float), np.asarray(n, dtype=float)
    p = k / n
    denom = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denom
    half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return centre - half, centre + half


def rate_table(target: pd.Series, by: pd.Series) -> pd.DataFrame:
    """Tagging rate per group with size, Wilson CI, lift and share of all tagged customers."""
    g = target.groupby(by, observed=True).agg(n="size", tagged="sum")
    g["rate"] = g["tagged"] / g["n"]
    g["ci_low"], g["ci_high"] = wilson_ci(g["tagged"], g["n"])
    g["lift_vs_overall"] = g["rate"] / target.mean()
    g["share_of_customers"] = g["n"] / len(target)
    g["share_of_tagged"] = g["tagged"] / target.sum()
    return g


def cramers_v(x: pd.Series, y: pd.Series) -> float:
    """Cramer's V (bias-corrected) between two categorical variables."""
    from scipy.stats import chi2_contingency
    ct = pd.crosstab(x, y)
    chi2 = chi2_contingency(ct, correction=False)[0]
    n = ct.to_numpy().sum()
    r, k = ct.shape
    phi2 = max(0, chi2 / n - (k - 1) * (r - 1) / (n - 1))
    rc, kc = r - (r - 1) ** 2 / (n - 1), k - (k - 1) ** 2 / (n - 1)
    return float(np.sqrt(phi2 / max(1e-12, min(kc - 1, rc - 1))))


# ---------- grouping rules (same rules in both windows) ----------
def age_group(s: pd.Series) -> pd.Series:
    return pd.cut(s, [0, 30, 40, 50, 60, 200], labels=["<=30", "31-40", "41-50", "51-60", ">60"])


def income_group(s: pd.Series) -> pd.Series:
    bins = [-1, 0, 18e6, 23e6, 30e6, np.inf]
    labels = ["Zero", "<=18M", "18-23M", "23-30M", ">30M"]
    return pd.cut(s, bins, labels=labels)


def product_group(s: pd.Series) -> pd.Series:
    """1, 2, 3+ products (based on the last quarter of the window)."""
    return s.clip(upper=3).map({1: "1", 2: "2", 3: "3+"}).astype("category")


def fit_balance_cutpoints(features: pd.DataFrame) -> tuple[float, float]:
    """Tertile cut points of mean balance among customers with some balance (fit on Data All)."""
    nz = features.loc[features["n_zero_balance_quarters"] < 4, "balance_mean"]
    return tuple(nz.quantile([1 / 3, 2 / 3]).to_list())


def balance_tier(features: pd.DataFrame, cuts: tuple[float, float]) -> pd.Series:
    c1, c2 = cuts
    t = pd.Series("High", index=features.index)
    t[features["balance_mean"] <= c2] = "Mid"
    t[features["balance_mean"] <= c1] = "Low"
    t[features["n_zero_balance_quarters"] == 4] = "No balance"
    return pd.Categorical(t, ["No balance", "Low", "Mid", "High"], ordered=True)


def assign_segments(features: pd.DataFrame) -> pd.Series:
    """Rule-based, mutually exclusive customer segments (same rules in both windows)."""
    prod = product_group(features["products_end"]).astype(str)
    funded = np.where(features["n_zero_balance_quarters"] == 4, "no balance", "funded")
    seg = pd.Series(prod + " product(s), " + funded, index=features.index)
    seg[features["card_start"] == 0] = "No card until final quarter"
    return seg


# ---------- plotting ----------
def savefig(fig, name: str, fig_dir: str | Path = "../figures") -> None:
    Path(fig_dir).mkdir(parents=True, exist_ok=True)
    fig.savefig(Path(fig_dir) / name, dpi=150, bbox_inches="tight")


def plot_rate_bars(ax, table: pd.DataFrame, overall: float, color: str, title: str,
                   xlabel: str = "", rotate: int = 0, annotate_n: bool = True, ymax: float | None = None) -> None:
    """Bar chart of tagging rate with 95% CI whiskers, group size labels and overall-rate line."""
    x = np.arange(len(table))
    yerr = np.vstack([table["rate"] - table["ci_low"], table["ci_high"] - table["rate"]])
    ax.bar(x, table["rate"], color=color, alpha=0.85, yerr=yerr,
           error_kw={"elinewidth": 1, "capsize": 2, "ecolor": "#333"})
    ax.axhline(overall, ls="--", lw=1, color="#555")
    ax.set_xticks(x)
    ax.set_xticklabels([str(i) for i in table.index], rotation=rotate,
                       ha="right" if rotate else "center", fontsize=8)
    ax.set_ylim(0, ymax if ymax is not None else min(1.05, max(0.5, float(table["ci_high"].max()) + 0.08)))
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_title(title, fontsize=10, fontweight="bold")
    ax.set_xlabel(xlabel, fontsize=9)
    if annotate_n:
        for xi, (n, r) in enumerate(zip(table["n"], table["rate"])):
            ax.text(xi, 0.01, f"n={n:,}", ha="center", va="bottom", fontsize=6.5,
                    rotation=90 if len(table) > 8 else 0, color="white")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def rate_panel(tab_all: pd.DataFrame, tab_val: pd.DataFrame, overall_all: float, overall_val: float,
               title: str, xlabel: str, name: str, rotate: int = 0, fig_dir="../figures", figsize=(11, 3.8)):
    """Side-by-side tagging-rate bars for Data All (Q1-Q4) and Data Validasi (Q2-Q5)."""
    fig, axes = plt.subplots(1, 2, figsize=figsize, sharey=True)
    # one common y-limit for both panels: the larger of the two, otherwise the last panel drawn would clip the other one
    ymax = min(1.05, max(0.5, float(max(tab_all["ci_high"].max(), tab_val["ci_high"].max())) + 0.08))
    plot_rate_bars(axes[0], tab_all, overall_all, PALETTE["All"], "Data All (Q1-Q4)", xlabel, rotate, ymax=ymax)
    plot_rate_bars(axes[1], tab_val, overall_val, PALETTE["Validasi"], "Data Validasi (Q2-Q5)", xlabel, rotate, ymax=ymax)
    axes[0].set_ylabel("Tagging rate (dashed = overall)")
    fig.suptitle(title, fontsize=12, fontweight="bold", y=1.03)
    fig.tight_layout()
    savefig(fig, name, fig_dir)
    return fig
