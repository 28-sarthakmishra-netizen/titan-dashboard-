"""
Red-flag checks for the Titan dashboard  (page 6: "Red flag check").

These are SCREENING tools used in forensic accounting / fraud analytics. A flag does NOT mean
anything is wrong - it means "this number needs checking". The dashboard is public, so the
wording is always "warning sign" or "needs checking", never a conclusion.

1. Beneish M-Score (8-variable model, Beneish 1999)
       M = -4.84 + 0.920*DSRI + 0.528*GMI + 0.404*AQI + 0.892*SGI + 0.115*DEPI
                 - 0.172*SGAI + 4.679*TATA - 0.327*LVGI
   M above -1.78  -> warning sign (the cut-off in Beneish's paper)
   M between -2.22 and -1.78 -> grey zone, needs checking (-2.22 is a stricter cut-off often quoted)
   M below -2.22  -> low likelihood of earnings manipulation

2. Accruals ratio  = (Net profit - Cash from operations) / average total assets
   Large positive accruals = profit is running ahead of cash.

3. CFO to PAT = Cash from operations / Net profit
   Below 1 means only part of the profit arrived as cash.

4. Receivables growth vs revenue growth
   If money owed by customers grows much faster than sales, sales may be booked too early.

Every input comes from titan_financials.csv (consolidated, Rs crore).
"""

import numpy as np
import pandas as pd

# Beneish (1999) 8-variable model weights
WEIGHTS = {"DSRI": 0.920, "GMI": 0.528, "AQI": 0.404, "SGI": 0.892, "DEPI": 0.115,
           "SGAI": -0.172, "TATA": 4.679, "LVGI": -0.327}
INTERCEPT = -4.84
CUTOFF_WARNING = -1.78     # Beneish (1999)
CUTOFF_GREY = -2.22        # stricter cut-off often used in practice

# What each index means, in plain words (shown on the page)
INDEX_HELP = {
    "DSRI": ("Days sales in receivables index", "Receivables ÷ sales, this year vs last year. Above 1 = customers taking longer to pay (or sales booked early)."),
    "GMI": ("Gross margin index", "Last year's gross margin ÷ this year's. Above 1 = margins are falling, which raises pressure to manage earnings."),
    "AQI": ("Asset quality index", "Share of 'soft' assets (not current assets or PPE) this year vs last. Above 1 = more costs may be parked as assets."),
    "SGI": ("Sales growth index", "Sales this year ÷ last year. Fast growth is not wrong, but it puts pressure on systems and targets."),
    "DEPI": ("Depreciation index", "Last year's depreciation rate ÷ this year's. Above 1 = assets depreciated more slowly (profit boosted)."),
    "SGAI": ("SG&A index", "Selling, general & admin costs ÷ sales, this year vs last. (Employee + other expenses used here.)"),
    "LVGI": ("Leverage index", "Liabilities ÷ total assets, this year vs last. Above 1 = more debt, tighter loan covenants."),
    "TATA": ("Total accruals to total assets", "(Net profit − operating cash flow) ÷ total assets. The biggest driver: profit not backed by cash."),
}


def beneish(f: pd.DataFrame) -> pd.DataFrame:
    """f: rows = years, columns = line items (as in titan_financials.csv). Returns the 8 indices + M-Score."""
    sales = f["revenue"]
    rec = f["trade_receivables"]
    gm = (sales - f["cogs"]) / sales
    soft = 1 - (f["current_assets"] + f["ppe"]) / f["total_assets"]
    dep_rate = f["depreciation"] / (f["depreciation"] + f["ppe"])
    sga = (f["employee_cost"] + f["other_expenses"]) / sales
    noncurrent_liab = f["total_assets"] - f["total_equity"] - f["current_liabilities"]
    lev = (f["current_liabilities"] + noncurrent_liab) / f["total_assets"]

    out = pd.DataFrame(index=f.index)
    out["DSRI"] = (rec / sales) / (rec / sales).shift(1)
    out["GMI"] = gm.shift(1) / gm
    out["AQI"] = soft / soft.shift(1)
    out["SGI"] = sales / sales.shift(1)
    out["DEPI"] = dep_rate.shift(1) / dep_rate
    out["SGAI"] = sga / sga.shift(1)
    out["LVGI"] = lev / lev.shift(1)
    out["TATA"] = (f["pat"] - f["cfo"]) / f["total_assets"]
    out["M"] = INTERCEPT + sum(out[k] * w for k, w in WEIGHTS.items())
    return out.iloc[1:]       # first year has no "last year" to compare with


def contributions(b: pd.DataFrame, year: str) -> pd.Series:
    """How much each index adds to the M-Score in one year (weight x value)."""
    return pd.Series({k: b.loc[year, k] * w for k, w in WEIGHTS.items()})


# A "nothing changed" company: every index = 1 and accruals (TATA) = 0  ->  M = -2.48
NEUTRAL_M = INTERCEPT + sum(w for k, w in WEIGHTS.items() if k != "TATA")


def drivers(b: pd.DataFrame, year: str) -> pd.Series:
    """
    What pushed the M-Score above or below a 'nothing changed' company (M = -2.48).
    Each bar = weight x (index - 1);  for TATA = weight x TATA.  The bars add up to M - NEUTRAL_M.
    """
    d = {k: w * (b.loc[year, k] - (0 if k == "TATA" else 1)) for k, w in WEIGHTS.items()}
    return pd.Series(d).sort_values(ascending=False)


def m_zone(m: float, cutoff: float = CUTOFF_WARNING, grey: float = CUTOFF_GREY) -> str:
    if m is None or np.isnan(m):
        return "n/a"
    if m > cutoff:
        return "Warning sign"
    if m > grey:
        return "Needs checking"
    return "Low"


def red_flags(f: pd.DataFrame, accrual_limit: float = 10.0, cfo_limit: float = 0.8, gap_limit: float = 10.0) -> pd.DataFrame:
    """All four required checks, year by year (values + a status word)."""
    avg_ta = (f["total_assets"] + f["total_assets"].shift(1)) / 2
    avg_ta = avg_ta.fillna(f["total_assets"])
    t = pd.DataFrame(index=f.index)
    t["accruals_ratio"] = (f["pat"] - f["cfo"]) / avg_ta * 100
    t["cfo_pat"] = f["cfo"] / f["pat"]
    t["cfo_ex_gold"] = f["cfo"] - f.get("gold_loan_cfo", 0)
    t["cfo_pat_ex_gold"] = t["cfo_ex_gold"] / f["pat"]
    t["rev_growth"] = f["revenue"].pct_change() * 100
    t["rec_growth"] = f["trade_receivables"].pct_change() * 100
    t["growth_gap"] = t["rec_growth"] - t["rev_growth"]
    t["receivable_days"] = f["trade_receivables"] / f["revenue"] * 365
    t["inv_growth"] = f["inventories"].pct_change() * 100
    t["inv_gap"] = t["inv_growth"] - t["rev_growth"]

    def s_accr(v):
        return "n/a" if np.isnan(v) else ("Warning sign" if v > accrual_limit else "Needs checking" if v > accrual_limit / 2 else "OK")

    def s_cfo(v):
        return "n/a" if np.isnan(v) else ("Warning sign" if v < 0 else "Needs checking" if v < cfo_limit else "OK")

    def s_gap(v):
        return "n/a" if np.isnan(v) else ("Warning sign" if v > gap_limit * 2 else "Needs checking" if v > gap_limit else "OK")

    t["accruals_status"] = t["accruals_ratio"].map(s_accr)
    t["cfo_status"] = t["cfo_pat"].map(s_cfo)
    t["gap_status"] = t["growth_gap"].map(s_gap)
    return t
