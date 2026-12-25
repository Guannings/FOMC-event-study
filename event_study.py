#!/usr/bin/env python3
"""
FOMC Event Study with the Fama-French 3-Factor Model
=====================================================
Investments Final Project --- June 2026, corrected December 2026

Pulls daily adjusted-close prices for 30 large-cap US stocks (Yahoo Finance)
and the daily Fama-French 3-factor data set + risk-free rate (Ken French's
Data Library), runs an OLS regression on the [-250, -30] trading-day
pre-event window for each (firm x event) pair, computes abnormal returns
over the [-5, +5] event window, the CAAR trajectory, and tests on the
windows [-1, +1], [0, +1] and [0, +5].

t = 0 is the day the FOMC statement is released (14:00 ET, before the
close), so the close-to-close return of day 0 contains the announcement.

Two samples are run:
  paper   the nine rate changes the June 2026 paper used  -> ./results/
  all17   every target-range change, Mar 2022 - Dec 2025  -> ./results/all17/

Every test is reported twice: treating the firm-events as independent (as
the paper did) and at the event level, where each announcement counts once.
Firms share one shock on an announcement day, so the event-level figures
are the ones to read.

Outputs (per sample):
  abnormal_returns.csv      AR per (firm, event, t); every table below can be
                            rebuilt from this file without any download
  betas.csv                 Per-firm-event alpha + 3 betas + R^2
  aar_caar_by_t.csv         Average AR and CAAR by event-time t, with an
                            event-level 95% band for the CAAR
  car_per_firm_event.csv    CAR per (firm, event) for each test window
  test_results.csv          Pooled tests for the three windows
  split_hike_cut.csv        Pooled tests separately for hikes and cuts
  sector_ttests.csv         Sector tests by window
  sector_by_direction.csv   Sector mean CAR on hikes and on cuts
  sector_signed_tests.csv   Sector tests of the stated hypotheses
  bootstrap_ci.csv          Bootstrap-by-event CI for each window
  pre_event_drift.csv       Test of the run-up over [-5, -1]
  caar_plot.png             CAAR trajectory with the event-level band
  caar_by_sector.png        Sector breakdown of CAAR

Requirements:
  pip install -r requirements.txt

Run:
  python event_study.py              # download, save a snapshot in ./data/, run
  python event_study.py --offline    # reuse the snapshot in ./data/
"""

import argparse
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t as student_t
from scipy.stats import ttest_1samp


# ============================================================
# CONFIGURATION
# ============================================================

# 30 firms with sector tags (used for the cross-sectional discussion)
TICKERS = {
    # Banks
    "JPM": "Banks", "BAC": "Banks", "WFC": "Banks", "C": "Banks",
    "GS": "Banks", "MS": "Banks",
    # REITs
    "O": "REITs", "SPG": "REITs", "PLD": "REITs", "EQIX": "REITs",
    "AMT": "REITs", "WELL": "REITs",
    # Utilities
    "NEE": "Utilities", "DUK": "Utilities", "SO": "Utilities",
    "AEP": "Utilities", "EXC": "Utilities",
    # Mega-cap tech
    "AAPL": "Tech", "MSFT": "Tech", "GOOGL": "Tech", "AMZN": "Tech",
    "NVDA": "Tech", "META": "Tech",
    # Consumer Discretionary
    "HD": "Consumer Disc.", "NKE": "Consumer Disc.", "SBUX": "Consumer Disc.",
    # Industrials
    "CAT": "Industrials", "DE": "Industrials",
    # Energy (control group, weak rate linkage)
    "XOM": "Energy", "CVX": "Energy",
}

# Sign of the abnormal return each sector is predicted to show after a HIKE
# (the paper's hypotheses; for a cut the predicted sign is the opposite).
# Energy is the control group and carries no prediction.
HYPOTHESIS_SIGN_ON_HIKE = {
    "Banks": +1, "REITs": -1, "Utilities": -1, "Tech": -1,
    "Consumer Disc.": -1, "Industrials": -1,
}

# Every change to the federal funds target range from March 2022 through
# December 2025. The date is the day the FOMC statement was RELEASED, read
# from the statement page itself:
#   https://www.federalreserve.gov/newsevents/pressreleases/monetaryYYYYMMDDa.htm
# The table at federalreserve.gov/monetarypolicy/openmarket.htm lists each
# change one day later (the day the new range took effect). Until December
# 2026 this script used those later dates, so its "day 0" was really day +1.
# Columns: announcement date, change in bp, note, in the paper's sample?
EVENTS = [
    ("2022-03-16", +25, "First hike of the cycle",              True),
    ("2022-05-04", +50, "",                                     False),
    ("2022-06-15", +75, "First +75 bp move since 1994",         True),
    ("2022-07-27", +75, "",                                     False),
    ("2022-09-21", +75, "Third +75 bp move in a row",           True),
    ("2022-11-02", +75, "",                                     False),
    ("2022-12-14", +50, "",                                     False),
    ("2023-02-01", +25, "",                                     False),
    ("2023-03-22", +25, "Hike during the SVB stress",           True),
    ("2023-05-03", +25, "",                                     False),
    ("2023-07-26", +25, "Last hike of the cycle",               False),
    ("2024-09-18", -50, "First cut of the cycle",               True),
    ("2024-11-07", -25, "Thursday meeting (election week)",     False),
    ("2024-12-18", -25, "Cut with fewer cuts projected ahead",  True),
    ("2025-09-17", -25, "First cut of 2025",                    True),
    ("2025-10-29", -25, "",                                     True),
    ("2025-12-10", -25, "",                                     True),
]

N_BOOT = 2000   # bootstrap replications for the event-level CI
SEED = 42

START_DATE   = "2021-01-01"
END_DATE     = "2026-06-13"
EST_WINDOW   = (-250, -30)        # trading days relative to t = 0, both ends included
EVENT_WINDOW = (-5,  +5)          # trading days relative to t = 0
TEST_WINDOWS = [(-1, 1), (0, 1), (0, 5)]
PRE_EVENT_WINDOW = (-5, -1)       # the run-up; reported separately, see pre_event_table()
MIN_OBS_FOR_REG = 100             # require this many usable days in estimation window

OUTPUT_DIR = Path("results")
DATA_DIR = Path("data")           # local snapshot of the downloads; not committed
FF3_URL = ("https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
           "F-F_Research_Data_Factors_daily_CSV.zip")
FACTORS = ["Mkt-RF", "SMB", "HML"]


def statement_url(date):
    """The Fed's page for the statement released on `date`."""
    return ("https://www.federalreserve.gov/newsevents/pressreleases/"
            f"monetary{pd.Timestamp(date):%Y%m%d}a.htm")


def events_frame(sample="paper"):
    """The event list as a DataFrame; sample is 'paper' (nine) or 'all17'."""
    df = pd.DataFrame(EVENTS, columns=["event", "change_bp", "note", "in_paper"])
    df["direction"] = np.where(df["change_bp"] > 0, "hike", "cut")
    if sample == "paper":
        df = df[df["in_paper"]]
    elif sample != "all17":
        raise ValueError(f"unknown sample {sample!r}")
    return df.reset_index(drop=True)


# ============================================================
# DATA LOADERS
# ============================================================

def download_ff3_factors():
    """Daily Fama-French 3-factor data + risk-free rate from Ken French.

    Returns a DataFrame indexed by date with columns ['Mkt-RF','SMB','HML','RF'],
    in decimal form (NOT percent --- already divided by 100).
    """
    import requests
    print("Downloading Fama-French factors from Ken French Data Library...")
    r = requests.get(FF3_URL, timeout=30)
    r.raise_for_status()

    z = zipfile.ZipFile(io.BytesIO(r.content))
    csv_name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
    with z.open(csv_name) as f:
        raw = f.read().decode("latin-1")

    lines = raw.split("\n")
    # The daily file has a header somewhere after the title block.
    header_idx = next(i for i, line in enumerate(lines)
                      if "Mkt-RF" in line and "SMB" in line)

    data_lines = [lines[header_idx]]
    for line in lines[header_idx + 1:]:
        # Daily rows start with an 8-digit date YYYYMMDD; anything else ends the block
        first = line.split(",")[0].strip()
        if not (first.isdigit() and len(first) == 8):
            break
        data_lines.append(line)

    df = pd.read_csv(io.StringIO("\n".join(data_lines)))
    df.columns = [c.strip() for c in df.columns]
    df = df.rename(columns={df.columns[0]: "Date"})
    df["Date"] = pd.to_datetime(df["Date"].astype(str), format="%Y%m%d")
    df = df.set_index("Date").sort_index()

    # *** CRITICAL: Ken French returns are in PERCENT (0.42 means 0.42%).
    # Divide by 100 so they match the decimal returns we compute from yfinance.
    for col in FACTORS + ["RF"]:
        df[col] = df[col].astype(float) / 100.0

    print(f"  Loaded FF3: {df.index.min().date()} -> {df.index.max().date()} "
          f"({len(df)} rows)")
    return df[FACTORS + ["RF"]]


def download_prices(tickers, start, end):
    """Daily adjusted close prices from Yahoo Finance.

    Returns a DataFrame indexed by date with one column per ticker.
    """
    import yfinance as yf
    print(f"Downloading {len(tickers)} tickers from Yahoo Finance...")
    df = yf.download(tickers, start=start, end=end,
                     auto_adjust=False, progress=False, group_by="column")
    # When multiple tickers requested, columns are a MultiIndex like (field, ticker)
    if isinstance(df.columns, pd.MultiIndex):
        df = df["Adj Close"]
    df = df.sort_index()
    df.index = pd.to_datetime(df.index).tz_localize(None)
    df.index.name = "Date"
    # A failed download comes back as an all-NaN column, not as an error.
    empty = [t for t in tickers if t not in df.columns or df[t].notna().sum() == 0]
    if empty:
        raise RuntimeError(f"Yahoo Finance returned no data for {empty}; run again")
    print(f"  Loaded prices: {df.index.min().date()} -> {df.index.max().date()} "
          f"({len(df)} rows, {df.shape[1]} tickers)")
    return df[list(tickers)]


def write_long_prices(px):
    """Prices as (Date, ticker, adj_close) rows: the layout the SAS port reads."""
    (px.rename_axis(columns="ticker").stack().rename("adj_close").reset_index()
       .to_csv(DATA_DIR / "prices_long.csv", index=False))


def load_inputs(offline=False):
    """Prices and factors, downloaded or read back from the local snapshot.

    The snapshot (./data/prices.csv and ./data/ff3.csv, plus prices_long.csv
    for SAS) is what the R and SAS ports read, so all three use identical inputs.
    """
    px_path, ff_path = DATA_DIR / "prices.csv", DATA_DIR / "ff3.csv"
    if offline:
        if not (px_path.exists() and ff_path.exists()):
            raise SystemExit("--offline needs data/prices.csv and data/ff3.csv; "
                             "run once without --offline to create them")
        px = pd.read_csv(px_path, index_col="Date", parse_dates=True)
        ff = pd.read_csv(ff_path, index_col="Date", parse_dates=True)
        if not (DATA_DIR / "prices_long.csv").exists():
            write_long_prices(px)
        print(f"Read snapshot: prices {px.index.min().date()} -> {px.index.max().date()}, "
              f"factors to {ff.index.max().date()}")
        return px, ff
    ff = download_ff3_factors()
    px = download_prices(list(TICKERS.keys()), START_DATE, END_DATE)
    DATA_DIR.mkdir(exist_ok=True)
    px.to_csv(px_path)
    write_long_prices(px)
    # Only the dates the study can use; the full factor file starts in 1926.
    ff.loc[START_DATE:END_DATE].to_csv(ff_path)
    print(f"  Saved snapshot to {DATA_DIR}/ (not committed)")
    return px, ff


def build_panel(px, ff):
    """One row per trading day: simple returns per ticker plus the factors."""
    ret = px.pct_change().dropna(how="all")
    return ret.join(ff, how="inner").sort_index()


# ============================================================
# CORE EVENT-STUDY MECHANICS
# ============================================================

def event_position(index, date):
    """Row number of the announcement day. It must be a trading day in the data."""
    ts = pd.Timestamp(date)
    if ts not in index:
        raise ValueError(f"{ts.date()} is not a trading day in the data; "
                         "an announcement date is probably wrong")
    return index.get_loc(ts)


def estimate_ff3(panel, ticker, event_date):
    """OLS on the [-250, -30] estimation window for (ticker, event).

    Model: R_i - RF = alpha + b_mkt*(Mkt-RF) + b_smb*SMB + b_hml*HML + eps
    Returns dict with alpha, betas, R^2, n_obs, OR None if not enough data.
    """
    i = event_position(panel.index, event_date)
    start = i + EST_WINDOW[0]
    end = i + EST_WINDOW[1] + 1          # +1: the window includes t = -30
    if start < 0:
        return None

    win = panel.iloc[start:end]
    y = (win[ticker] - win["RF"]).to_numpy(dtype=float)
    X = np.column_stack([np.ones(len(win)), win[FACTORS].to_numpy(dtype=float)])
    mask = np.isfinite(y) & np.isfinite(X).all(axis=1)
    y, X = y[mask], X[mask]
    if len(y) < MIN_OBS_FOR_REG:
        return None

    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ coef
    r2 = 1.0 - (resid @ resid) / ((y - y.mean()) @ (y - y.mean()))
    return {"alpha": coef[0], "beta_mkt": coef[1], "beta_smb": coef[2],
            "beta_hml": coef[3], "r_squared": r2, "n_obs": int(len(y))}


def compute_event_window_ar(panel, ticker, event_date, betas):
    """Abnormal return on the [-5, +5] event window for (ticker, event).

    AR_t = R_t - E[R_t]
    E[R_t] = RF_t + alpha + b_mkt*(Mkt-RF)_t + b_smb*SMB_t + b_hml*HML_t
    Returns a Series indexed by event-time t in [-5, +5].
    """
    i = event_position(panel.index, event_date)
    start = i + EVENT_WINDOW[0]
    end = i + EVENT_WINDOW[1] + 1
    if start < 0 or end > len(panel):
        raise ValueError(f"event window around {event_date} runs outside the data")
    win = panel.iloc[start:end]

    expected = (win["RF"]
                + betas["alpha"]
                + betas["beta_mkt"] * win["Mkt-RF"]
                + betas["beta_smb"] * win["SMB"]
                + betas["beta_hml"] * win["HML"])
    ar = win[ticker] - expected
    ar.index = range(EVENT_WINDOW[0], EVENT_WINDOW[1] + 1)
    return ar


def build_abnormal_returns(panel, events):
    """All (firm, event) regressions and event-window ARs.

    Returns (ar_df, beta_df): ARs in long form, one row per (ticker, event, t),
    and one row of estimates per (ticker, event).
    """
    ar_records, beta_records = [], []
    for ticker, sector in TICKERS.items():
        for ev in events.itertuples(index=False):
            betas = estimate_ff3(panel, ticker, ev.event)
            if betas is None:
                continue
            tags = {"ticker": ticker, "event": ev.event, "sector": sector,
                    "change_bp": ev.change_bp, "direction": ev.direction}
            beta_records.append({**tags, **betas})
            ar = compute_event_window_ar(panel, ticker, ev.event, betas)
            for t, val in ar.items():
                if pd.notna(val):
                    ar_records.append({**tags, "t": int(t), "ar": float(val)})
    return pd.DataFrame(ar_records), pd.DataFrame(beta_records)


# ============================================================
# STATISTICS
# ============================================================

def window_label(w):
    return f"[{w[0]},{w[1]}]"


def firm_event_cars(ar_df, window):
    """CAR over `window` for every (ticker, event), with its tags."""
    m = (ar_df["t"] >= window[0]) & (ar_df["t"] <= window[1])
    keys = ["ticker", "event", "sector", "direction"]
    return ar_df[m].groupby(keys, sort=False)["ar"].sum().rename("car").reset_index()


def naive_test(cars):
    """One-sample t-test that treats every firm-event as independent.

    This is what the June 2026 paper reported. It overstates precision:
    thirty firms on one announcement day share one shock.
    """
    x = np.asarray(cars, dtype=float)
    if len(x) < 2:
        return {"t_naive": np.nan, "p_naive": np.nan, "N": len(x)}
    t, p = ttest_1samp(x, 0.0)
    return {"t_naive": float(t), "p_naive": float(p), "N": len(x)}


def event_level_test(cars):
    """One-sample t-test on event means: each announcement counts once.

    `cars` has columns 'event' and 'car'. With the same firms at every event
    the mean of the event means equals the pooled mean; only the standard
    error changes, and the test has (number of events - 1) degrees of freedom.
    """
    means = cars.groupby("event")["car"].mean()
    n = len(means)
    out = {"mean": float(means.mean()), "n_events": n,
           "t_event": np.nan, "p_event": np.nan,
           "ci_lo": np.nan, "ci_hi": np.nan,
           "n_events_positive": int((means > 0).sum())}
    if n >= 2:
        se = means.std(ddof=1) / np.sqrt(n)
        if se > 0:
            out["t_event"] = float(means.mean() / se)
            out["p_event"] = float(2 * student_t.sf(abs(out["t_event"]), n - 1))
            half = student_t.ppf(0.975, n - 1) * se
            out["ci_lo"], out["ci_hi"] = float(means.mean() - half), float(means.mean() + half)
    return out


def bootstrap_by_event(cars, n_boot=N_BOOT, seed=SEED):
    """Percentile CI for the mean CAR, resampling whole events with replacement."""
    means = cars.groupby("event")["car"].mean().to_numpy()
    rng = np.random.default_rng(seed)
    draws = means[rng.integers(0, len(means), size=(n_boot, len(means)))].mean(axis=1)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"boot_ci_lo": float(lo), "boot_ci_hi": float(hi), "boot_se": float(draws.std())}


def stars(p):
    if not np.isfinite(p):
        return ""
    return "***" if p < 0.01 else ("**" if p < 0.05 else ("*" if p < 0.10 else ""))


def car_test_row(cars):
    """Mean CAR with both tests, in percent where it is a return."""
    ev = event_level_test(cars)
    nv = naive_test(cars["car"])
    return {
        "mean_CAR_pct": ev["mean"] * 100,
        "std_CAR_pct": cars["car"].std() * 100,
        "N": nv["N"], "t_naive": nv["t_naive"], "p_naive": nv["p_naive"],
        "n_events": ev["n_events"], "n_events_positive": ev["n_events_positive"],
        "t_event": ev["t_event"], "p_event": ev["p_event"],
        "ci95_lo_pct": ev["ci_lo"] * 100, "ci95_hi_pct": ev["ci_hi"] * 100,
        "sig_event": stars(ev["p_event"]),
    }


def pooled_table(ar_df):
    rows = []
    for w in TEST_WINDOWS:
        cars = firm_event_cars(ar_df, w)
        rows.append({"window": window_label(w), **car_test_row(cars)})
    return pd.DataFrame(rows)


def split_table(ar_df):
    rows = []
    for direction in ["hike", "cut"]:
        for w in TEST_WINDOWS:
            cars = firm_event_cars(ar_df, w)
            cars = cars[cars["direction"] == direction]
            if cars.empty:
                continue
            rows.append({"direction": direction, "window": window_label(w), **car_test_row(cars)})
    return pd.DataFrame(rows)


def sector_table(ar_df):
    rows = []
    for sector in sorted(ar_df["sector"].unique()):
        for w in TEST_WINDOWS:
            cars = firm_event_cars(ar_df, w)
            cars = cars[cars["sector"] == sector]
            rows.append({"sector": sector, "window": window_label(w), **car_test_row(cars)})
    return pd.DataFrame(rows)


def sector_by_direction_table(ar_df):
    """Sector mean CAR on hikes and on cuts separately (event-level tests)."""
    rows = []
    for sector in sorted(ar_df["sector"].unique()):
        for direction in ["hike", "cut"]:
            for w in TEST_WINDOWS:
                cars = firm_event_cars(ar_df, w)
                cars = cars[(cars["sector"] == sector) & (cars["direction"] == direction)]
                if cars.empty:
                    continue
                rows.append({"sector": sector, "direction": direction,
                             "window": window_label(w), **car_test_row(cars)})
    return pd.DataFrame(rows)


def sector_signed_table(ar_df):
    """Test the paper's hypotheses directly.

    Each CAR is multiplied by +1 if it has the predicted sign for that sector
    and that policy direction, and by -1 otherwise (banks: up on a hike, down
    on a cut; the rate-sensitive sectors the reverse). A positive mean supports
    the hypothesis. Pooling hikes and cuts without this sign, as the sector
    table does, does not test it.
    """
    rows = []
    for sector, sign_on_hike in HYPOTHESIS_SIGN_ON_HIKE.items():
        for w in TEST_WINDOWS:
            cars = firm_event_cars(ar_df, w)
            cars = cars[cars["sector"] == sector].copy()
            if cars.empty:
                continue
            direction_sign = np.where(cars["direction"] == "hike", 1.0, -1.0)
            cars["car"] = cars["car"] * direction_sign * sign_on_hike
            r = car_test_row(cars)
            rows.append({
                "sector": sector,
                "predicted_on_hike": "AR > 0" if sign_on_hike > 0 else "AR < 0",
                "window": window_label(w),
                "signed_mean_CAR_pct": r["mean_CAR_pct"],
                "n_events": r["n_events"],
                "n_events_as_predicted": r["n_events_positive"],
                "t_event": r["t_event"], "p_event": r["p_event"],
                "sig_event": r["sig_event"],
            })
    return pd.DataFrame(rows)


def bootstrap_table(ar_df):
    rows = []
    for w in TEST_WINDOWS:
        cars = firm_event_cars(ar_df, w)
        b = bootstrap_by_event(cars)
        naive_se = cars["car"].std() / np.sqrt(len(cars))
        rows.append({
            "window": window_label(w),
            "point_est_pct": cars["car"].mean() * 100,
            "ci_2.5_pct": b["boot_ci_lo"] * 100, "ci_97.5_pct": b["boot_ci_hi"] * 100,
            "bootstrap_SE_pct": b["boot_se"] * 100, "naive_SE_pct": naive_se * 100,
            "SE_ratio": b["boot_se"] / naive_se,
            "n_events": cars["event"].nunique(), "n_boot": N_BOOT,
        })
    return pd.DataFrame(rows)


def caar_table(ar_df):
    """AAR and CAAR by event time, with an event-level 95% band for the CAAR.

    The band is built from each event's own CAAR path (its firms averaged),
    so it reflects how much the path differs from one announcement to the next.
    """
    aar = ar_df.groupby("t")["ar"].mean()
    out = pd.DataFrame({"AAR": aar, "CAAR": aar.cumsum()})
    daily = ar_df.groupby(["event", "t"])["ar"].mean().unstack("t").sort_index(axis=1)
    per_event = daily.cumsum(axis=1)
    n = len(per_event)
    if n >= 2:
        se_day = daily.std(ddof=1) / np.sqrt(n)
        out["AAR_t_event"] = out["AAR"] / se_day
        out["AAR_p_event"] = 2 * student_t.sf(out["AAR_t_event"].abs(), n - 1)
        half = student_t.ppf(0.975, n - 1) * per_event.std(ddof=1) / np.sqrt(n)
        out["CAAR_ci95_lo"], out["CAAR_ci95_hi"] = out["CAAR"] - half, out["CAAR"] + half
    return out


def pre_event_table(ar_df):
    """The run-up before the announcement, tested instead of narrated.

    [-5, -1] is not one of the paper's three windows. It is reported because
    the CAAR path falls over these days and the paper described that fall
    without testing it.
    """
    cars = firm_event_cars(ar_df, PRE_EVENT_WINDOW)
    rows = [{"sample": "all", "window": window_label(PRE_EVENT_WINDOW), **car_test_row(cars)}]
    for direction in ["hike", "cut"]:
        sub = cars[cars["direction"] == direction]
        if not sub.empty:
            rows.append({"sample": direction, "window": window_label(PRE_EVENT_WINDOW),
                         **car_test_row(sub)})
    return pd.DataFrame(rows)


# ============================================================
# PLOTS
# ============================================================

def plot_caar(summary, n_events, n_firms, n_obs, out_path):
    """CAAR trajectory with the event-level 95% band."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9, 5.5))
    x = summary.index.values
    y = summary["CAAR"].values * 100.0  # decimal -> percent

    if "CAAR_ci95_lo" in summary:
        ax.fill_between(x, summary["CAAR_ci95_lo"] * 100, summary["CAAR_ci95_hi"] * 100,
                        alpha=0.18, color="navy", linewidth=0,
                        label=f"95% band across the {n_events} announcements")
    ax.axhline(0, color="gray", linewidth=0.8)
    ax.axvline(0, color="firebrick", linestyle="--", linewidth=1.2,
               label="FOMC statement day (t = 0)")
    ax.plot(x, y, marker="o", linewidth=2, color="navy", label="Average CAR")
    ax.set_xlabel("Event time $t$ (trading days)")
    ax.set_ylabel("Cumulative average abnormal return (%)")
    ax.set_title(f"CAAR around FOMC rate decisions "
                 f"({n_events} events $\\times$ {n_firms} firms, "
                 f"$N = {n_obs}$ firm-events)")
    ax.set_xticks(range(EVENT_WINDOW[0], EVENT_WINDOW[1] + 1))
    ax.grid(alpha=0.3)
    ax.legend(loc="best", frameon=True)
    plt.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)
    print(f"  Wrote {out_path}")


def plot_sector_caar(ar_df, out_path):
    """Sector breakdown: one CAAR line per sector group."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    sector_caar = (ar_df.groupby(["sector", "t"])["ar"].mean()
                        .unstack("t").cumsum(axis=1))
    fig, ax = plt.subplots(figsize=(10, 6))
    for sector in sector_caar.index:
        ax.plot(sector_caar.columns, sector_caar.loc[sector].values * 100,
                marker="o", linewidth=1.5, label=sector)
    ax.axhline(0, color="gray", linewidth=0.8)
    ax.axvline(0, color="firebrick", linestyle="--", linewidth=1.2)
    ax.set_xlabel("Event time $t$ (trading days)")
    ax.set_ylabel("CAAR (%)")
    ax.set_title("CAAR by sector --- FOMC rate decisions")
    ax.set_xticks(range(EVENT_WINDOW[0], EVENT_WINDOW[1] + 1))
    ax.grid(alpha=0.3)
    ax.legend(loc="best", frameon=True, ncol=2)
    plt.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)
    print(f"  Wrote {out_path}")


# ============================================================
# ONE SAMPLE, START TO FINISH
# ============================================================

def analyse(ar_df):
    """Every table, built from the abnormal returns alone."""
    cars = pd.concat(
        [firm_event_cars(ar_df, w).set_index(["ticker", "event"])["car"].rename(window_label(w))
         for w in TEST_WINDOWS], axis=1)
    return {
        "aar_caar_by_t": caar_table(ar_df),
        "car_per_firm_event": cars,
        "test_results": pooled_table(ar_df),
        "split_hike_cut": split_table(ar_df),
        "sector_ttests": sector_table(ar_df),
        "sector_by_direction": sector_by_direction_table(ar_df),
        "sector_signed_tests": sector_signed_table(ar_df),
        "bootstrap_ci": bootstrap_table(ar_df),
        "pre_event_drift": pre_event_table(ar_df),
    }


def run_sample(panel, sample, out_dir, make_plots=True):
    events = events_frame(sample)
    n_pairs = len(TICKERS) * len(events)
    print(f"\n=== Sample '{sample}': {len(events)} announcements "
          f"({(events.direction == 'hike').sum()} hikes, {(events.direction == 'cut').sum()} cuts) ===")
    print(f"Running {n_pairs} FF3 estimations + event-window AR computations...")

    ar_df, beta_df = build_abnormal_returns(panel, events)
    n_firm_events = ar_df.groupby(["ticker", "event"]).ngroups
    print(f"  Successful regressions: {len(beta_df)} / {n_pairs}")
    print(f"  Estimation observations per regression: "
          f"{beta_df['n_obs'].min()} to {beta_df['n_obs'].max()}")
    print(f"  Median R^2: {beta_df['r_squared'].median():.3f}")

    out_dir.mkdir(parents=True, exist_ok=True)
    ar_df.to_csv(out_dir / "abnormal_returns.csv", index=False)
    beta_df.to_csv(out_dir / "betas.csv", index=False)

    tables = analyse(ar_df)
    for name, table in tables.items():
        keep_index = name in ("aar_caar_by_t", "car_per_firm_event")
        table.to_csv(out_dir / f"{name}.csv", index=keep_index)

    summary = tables["aar_caar_by_t"]
    print("\nCAAR trajectory (in percent):")
    print((summary[["AAR", "CAAR"]] * 100).round(4).to_string())

    print("\nPooled tests (mean CAR in percent; 'naive' treats firm-events as "
          "independent, 'event' counts each announcement once):")
    for r in tables["test_results"].itertuples(index=False):
        print(f"  {r.window:8s} mean = {r.mean_CAR_pct:+.4f}%   "
              f"naive t = {r.t_naive:+.3f} (p = {r.p_naive:.4f}, N = {r.N})   "
              f"event t = {r.t_event:+.3f} (p = {r.p_event:.4f}, {r.n_events} events)")

    print("\nHike vs cut split:")
    for r in tables["split_hike_cut"].itertuples(index=False):
        print(f"  {r.direction:5s} {r.window:8s} mean = {r.mean_CAR_pct:+.4f}%   "
              f"naive t = {r.t_naive:+.3f} (p = {r.p_naive:.4f})   "
              f"event t = {r.t_event:+.3f} (p = {r.p_event:.4f}, {r.n_events} events)")

    print("\nSector tests, window [-1,+1]:")
    sec = tables["sector_ttests"]
    for r in sec[sec["window"] == "[-1,1]"].sort_values("mean_CAR_pct", ascending=False).itertuples(index=False):
        print(f"  {r.sector:15s} mean = {r.mean_CAR_pct:+.3f}%   "
              f"naive t = {r.t_naive:+.2f} (p = {r.p_naive:.4f})   "
              f"event t = {r.t_event:+.2f} (p = {r.p_event:.4f}) {r.sig_event}")

    print("\nSector hypotheses, signed so that a positive mean is as predicted, window [-1,+1]:")
    sgn = tables["sector_signed_tests"]
    for r in sgn[sgn["window"] == "[-1,1]"].itertuples(index=False):
        print(f"  {r.sector:15s} predicted on a hike: {r.predicted_on_hike}   "
              f"signed mean = {r.signed_mean_CAR_pct:+.3f}%   "
              f"as predicted in {r.n_events_as_predicted} of {r.n_events} events   "
              f"event t = {r.t_event:+.2f} (p = {r.p_event:.4f}) {r.sig_event}")

    print(f"\nBootstrap-by-event 95% CI ({N_BOOT} replications):")
    for r in tables["bootstrap_ci"].itertuples(index=False):
        print(f"  {r.window:8s} point = {r.point_est_pct:+.4f}%   "
              f"CI = [{r._2:+.4f}%, {r._3:+.4f}%]   "
              f"SE bootstrap / naive = {r.SE_ratio:.2f}")

    print("\nRun-up before the announcement, window [-5,-1]:")
    for r in tables["pre_event_drift"].itertuples(index=False):
        print(f"  {r.sample:5s} mean = {r.mean_CAR_pct:+.4f}%   "
              f"naive t = {r.t_naive:+.3f} (p = {r.p_naive:.4f})   "
              f"event t = {r.t_event:+.3f} (p = {r.p_event:.4f}, {r.n_events} events)")

    if make_plots:
        print("\nGenerating plots...")
        plot_caar(summary, len(events), len(TICKERS), n_firm_events, out_dir / "caar_plot.png")
        plot_sector_caar(ar_df, out_dir / "caar_by_sector.png")
    return ar_df, tables


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--offline", action="store_true",
                        help="reuse the snapshot in ./data/ instead of downloading")
    parser.add_argument("--no-plots", action="store_true")
    args = parser.parse_args()

    px, ff = load_inputs(offline=args.offline)
    panel = build_panel(px, ff)
    print(f"Panel: {panel.index.min().date()} -> {panel.index.max().date()} ({len(panel)} trading days)")

    run_sample(panel, "paper", OUTPUT_DIR, make_plots=not args.no_plots)
    run_sample(panel, "all17", OUTPUT_DIR / "all17", make_plots=not args.no_plots)
    print(f"\nDone. All outputs in {OUTPUT_DIR.absolute()}/")


if __name__ == "__main__":
    main()
