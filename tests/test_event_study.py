"""Checks that need no download.

They cover the three things that went wrong before December 2026: which day
counts as t = 0, what the estimation window contains, and how many independent
observations a test has. The last test rebuilds every committed table from the
committed abnormal returns.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import event_study as es

REPO = Path(__file__).resolve().parent.parent

# Statement release dates and changes (bp), read from the Fed's statement pages
# (federalreserve.gov/newsevents/pressreleases/monetaryYYYYMMDDa.htm) in
# December 2026. A second copy on purpose: editing the dates in the script
# without re-checking them against the Fed must fail here.
VERIFIED_ANNOUNCEMENTS = {
    "2022-03-16": +25, "2022-05-04": +50, "2022-06-15": +75, "2022-07-27": +75,
    "2022-09-21": +75, "2022-11-02": +75, "2022-12-14": +50, "2023-02-01": +25,
    "2023-03-22": +25, "2023-05-03": +25, "2023-07-26": +25, "2024-09-18": -50,
    "2024-11-07": -25, "2024-12-18": -25, "2025-09-17": -25, "2025-10-29": -25,
    "2025-12-10": -25,
}
# The dates this repository used until December 2026: the day each new range
# took effect, one day after the announcement.
EFFECTIVE_DATES_USED_BEFORE = {
    "2022-03-17", "2022-06-16", "2022-09-22", "2023-03-23", "2024-09-19",
    "2024-12-19", "2025-09-18", "2025-10-30", "2025-12-11",
}


def synthetic_panel(seed=0, jump=0.0, jump_offset=0):
    """Factor-model returns on business days, with an optional one-day jump
    in every stock `jump_offset` days from each announcement."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2021-01-04", "2026-06-12")
    n = len(idx)
    panel = pd.DataFrame(index=idx)
    panel["Mkt-RF"] = rng.normal(0.0004, 0.010, n)
    panel["SMB"] = rng.normal(0.0, 0.005, n)
    panel["HML"] = rng.normal(0.0, 0.005, n)
    panel["RF"] = 0.0001
    for k, ticker in enumerate(es.TICKERS):
        beta = 0.6 + 0.03 * k
        panel[ticker] = (panel["RF"] + beta * panel["Mkt-RF"] + 0.2 * panel["SMB"]
                         - 0.1 * panel["HML"] + rng.normal(0.0, 0.002, n))
    if jump:
        for date in VERIFIED_ANNOUNCEMENTS:
            pos = panel.index.get_loc(pd.Timestamp(date)) + jump_offset
            panel.iloc[pos, panel.columns.get_indexer(list(es.TICKERS))] += jump
    return panel[list(es.TICKERS) + ["Mkt-RF", "SMB", "HML", "RF"]]


def test_event_dates_are_the_verified_statement_days():
    dates = {d: bp for d, bp, _, _ in es.EVENTS}
    assert dates == VERIFIED_ANNOUNCEMENTS
    assert not set(dates) & EFFECTIVE_DATES_USED_BEFORE
    for d in dates:
        assert es.statement_url(d).endswith(f"monetary{d.replace('-', '')}a.htm")
    # Statements come out on the last day of a meeting: Wednesdays, except the
    # November 2024 meeting, which was moved a day for the election.
    weekdays = {d: pd.Timestamp(d).day_name() for d in dates}
    assert weekdays.pop("2024-11-07") == "Thursday"
    assert set(weekdays.values()) == {"Wednesday"}


def test_the_two_samples():
    paper, all17 = es.events_frame("paper"), es.events_frame("all17")
    assert len(paper) == 9 and (paper.direction == "hike").sum() == 4
    assert len(all17) == 17 and (all17.direction == "hike").sum() == 11
    # the paper's nine are the old dates moved back one trading day
    assert set(paper.event) == {str((pd.Timestamp(d) - pd.Timedelta(days=1)).date())
                                for d in EFFECTIVE_DATES_USED_BEFORE}


def test_day_zero_is_the_announcement_day():
    """A jump on the announcement day must show up at t = 0, not at t = -1."""
    panel = synthetic_panel(jump=0.02, jump_offset=0)
    ar_df, _ = es.build_abnormal_returns(panel, es.events_frame("all17"))
    by_t = ar_df.groupby("t")["ar"].mean()
    assert by_t[0] == pytest.approx(0.02, abs=0.001)
    assert abs(by_t.drop(0)).max() < 0.001

    # The same jump one day later is what the old dates would have called t = 0.
    panel = synthetic_panel(jump=0.02, jump_offset=1)
    ar_df, _ = es.build_abnormal_returns(panel, es.events_frame("all17"))
    by_t = ar_df.groupby("t")["ar"].mean()
    assert by_t[1] == pytest.approx(0.02, abs=0.001) and abs(by_t[0]) < 0.001


def test_a_date_that_is_not_a_trading_day_is_refused():
    panel = synthetic_panel()
    with pytest.raises(ValueError):
        es.event_position(panel.index, "2022-03-19")   # a Saturday


def test_estimation_window_is_minus_250_to_minus_30_inclusive():
    panel = synthetic_panel()
    event, ticker = "2023-03-22", "JPM"
    base = es.estimate_ff3(panel, ticker, event)
    assert base["n_obs"] == 221
    i = panel.index.get_loc(pd.Timestamp(event))
    col = panel.columns.get_loc(ticker)

    # Returns from t = -29 on are outside the window: changing them changes nothing.
    after = panel.copy()
    after.iloc[i - 29:, col] += 0.05
    assert es.estimate_ff3(after, ticker, event) == base

    # t = -30 and t = -250 are inside it, t = -251 is not.
    for offset, inside in ((-30, True), (-250, True), (-251, False)):
        moved = panel.copy()
        moved.iloc[i + offset, col] += 0.05
        changed = es.estimate_ff3(moved, ticker, event)["alpha"] != base["alpha"]
        assert changed == inside


def test_event_level_test_counts_each_announcement_once():
    # Three events, four firms each; inside an event every firm has the same CAR.
    cars = pd.DataFrame({
        "event": np.repeat(["a", "b", "c"], 4),
        "car": np.repeat([0.010, 0.030, 0.020], 4),
    })
    out = es.event_level_test(cars)
    means = np.array([0.010, 0.030, 0.020])
    expected_t = means.mean() / (means.std(ddof=1) / np.sqrt(3))
    assert out["n_events"] == 3
    assert out["mean"] == pytest.approx(0.02)
    assert out["t_event"] == pytest.approx(expected_t)
    # Treating the twelve identical-within-event rows as independent overstates it.
    assert es.naive_test(cars["car"])["t_naive"] > 2 * out["t_event"]


@pytest.mark.filterwarnings("ignore:Precision loss")   # the toy data are constant on purpose
def test_signed_test_separates_a_direction_effect_from_a_level_effect():
    """Banks up on hikes and down on cuts supports the hypothesis; banks up on
    both does not, although the unsigned sector mean is positive either way."""
    events = es.events_frame("all17")
    rows = []
    for ev in events.itertuples(index=False):
        for t in range(-5, 6):
            rows.append({"ticker": "JPM", "event": ev.event, "sector": "Banks",
                         "change_bp": ev.change_bp, "direction": ev.direction,
                         "t": t, "ar": 0.0})
    ar = pd.DataFrame(rows)

    up_on_both = ar.copy()
    up_on_both.loc[up_on_both.t == 0, "ar"] = 0.01
    signed = es.sector_signed_table(up_on_both)
    row = signed[signed.window == "[0,1]"].iloc[0]
    assert row.n_events_as_predicted == 11          # only the hikes
    assert row.signed_mean_CAR_pct == pytest.approx((11 - 6) / 17, rel=1e-9)

    by_direction = ar.copy()
    sign = np.where(by_direction.direction == "hike", 1.0, -1.0)
    by_direction.loc[by_direction.t == 0, "ar"] = (0.01 * sign)[by_direction.t == 0]
    signed = es.sector_signed_table(by_direction)
    row = signed[signed.window == "[0,1]"].iloc[0]
    assert row.n_events_as_predicted == 17
    assert row.signed_mean_CAR_pct == pytest.approx(1.0)


@pytest.mark.parametrize("folder", ["results", "results/all17"])
def test_committed_tables_rebuild_from_committed_abnormal_returns(folder):
    out = REPO / folder
    ar = pd.read_csv(out / "abnormal_returns.csv", dtype={"event": str})
    tables = es.analyse(ar)
    for name, table in tables.items():
        with_index = name in ("aar_caar_by_t", "car_per_firm_event")
        index_col = ({"aar_caar_by_t": 0, "car_per_firm_event": [0, 1]}[name]
                     if with_index else None)
        on_disk = pd.read_csv(out / f"{name}.csv", index_col=index_col)
        table = table.copy()
        # Text columns: an all-blank column (no stars) comes back from CSV as NaN.
        # "Not numeric" rather than "object", because pandas 3 gives text its own dtype.
        for col in table.columns:
            if not pd.api.types.is_numeric_dtype(table[col]):
                # via object: an all-blank column is read as float NaN, and filling a
                # float column with text is deprecated
                table[col] = table[col].astype(object).fillna("").astype(str)
                on_disk[col] = on_disk[col].astype(object).fillna("").astype(str)
        pd.testing.assert_frame_equal(on_disk, table, check_exact=False, rtol=1e-8,
                                      check_dtype=False, check_names=False)


def test_committed_r_outputs_match_python():
    """The R port, run on the same snapshot, must reproduce the pooled part."""
    py, r = REPO / "results", REPO / "results" / "r"

    path_py = pd.read_csv(py / "aar_caar_by_t.csv").set_index("t")[["AAR", "CAAR"]]
    path_r = pd.read_csv(r / "aar_caar_by_t.csv").set_index("t")[["AAR", "CAAR"]]
    assert (path_py - path_r).abs().to_numpy().max() < 1e-11

    cols = ["mean_CAR_pct", "std_CAR_pct", "t_naive", "p_naive", "t_event", "p_event"]
    tests_py = pd.read_csv(py / "test_results.csv").set_index("window")
    tests_r = pd.read_csv(r / "test_results.csv").set_index("window")
    assert (tests_py[cols] - tests_r[cols]).abs().to_numpy().max() < 1e-9
    assert (tests_py[["N", "n_events"]] == tests_r[["N", "n_events"]]).all().all()

    cols = ["alpha", "beta_mkt", "beta_smb", "beta_hml", "r_squared"]
    betas_py = pd.read_csv(py / "betas.csv").set_index(["ticker", "event"]).sort_index()
    betas_r = pd.read_csv(r / "betas.csv").set_index(["ticker", "event"]).sort_index()
    assert betas_py.index.equals(betas_r.index) and len(betas_r) == 270
    assert (betas_py[cols] - betas_r[cols]).abs().to_numpy().max() < 1e-11
