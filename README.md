# FOMC-event-study

![python](https://img.shields.io/badge/python-3.10%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![tests](https://github.com/Guannings/FOMC-event-study/actions/workflows/ci.yml/badge.svg)
![sample](https://img.shields.io/badge/sample-270%20firm%E2%80%93events-lightgrey)
![last commit](https://img.shields.io/github/last-commit/Guannings/fomc-event-study)

> **How do large US stocks move around FOMC rate decisions, once the market's own move is taken out?**
> Event study of 30 firms in seven sectors around 9 FOMC rate-change announcements
> from March 2022 through December 2025 (270 firm-event observations), with a
> Fama–French 3-factor expected-return benchmark. From the announcement day
> onward the average abnormal return is indistinguishable from zero. The days
> before it are not: the average firm loses 0.80 % against the benchmark over
> [−5, −1] (p = 0.007 with each announcement counted once). Utilities and REITs
> lose about 2 % over [−1, +1], and the rate-sensitivity hypotheses the study
> set out to test do not explain it. A second sample with all 17 rate changes
> of the period points the same way, more weakly.

<p align="center">
  <img src="results/caar_plot.png" alt="Pooled CAAR around FOMC rate decisions, t = -5 to t = +5, with a 95% band across the nine announcements" width="780">
</p>

## Corrections (December 2026)

This repository was audited in December 2026. Four things were wrong, and the
headline results changed.

| What was wrong | What it did | Now |
|---|---|---|
| **Event dates one day late** | All nine dates were the day the new target range took effect, read from the Fed's [open market operations table](https://www.federalreserve.gov/monetarypolicy/openmarket.htm). The statements were released the day before. "Day 0" was really day +1, so the window "[0, +1]" did not contain the announcement. | Dates are the statement release days, each checked on the Fed's own statement page (linked in the [events table](#events)). A test fails if they change. |
| **Firm-events treated as independent** | Six banks on one announcement day were tested as six observations. They share one shock (their CARs correlate at about 0.6), so the t-statistics were too large. | Every test is also run on event means, where each announcement counts once. Those are the figures to read. |
| **Sector hypotheses not tested** | The text said banks gain on hikes and that the signs reverse for cuts. The sector tests pooled hikes and cuts without a sign, and the data show no reversal. | A signed test of each hypothesis, plus sector means for hikes and cuts separately. |
| **R and SAS ports did not run** | They were described as equivalent to the Python script. The R script stopped at its event loop; the SAS program had several errors. | The R port runs and matches Python to within 1e-11 on the same data. The SAS program is corrected by reading and has not been run. |

Headline numbers for the [−1, +1] window, before and after:

| | As first published | Corrected |
|---|---|---|
| Pooled CAR | +0.09 % (t = +0.52, p = 0.601) | −0.38 % (t = −2.06, p = 0.073) |
| Banks | +1.23 % (t = +3.41, p = 0.001) | +0.99 % (t = +1.73, p = 0.121) |
| Utilities | −0.83 % (t = −3.28, p = 0.002) | −2.13 % (t = −3.86, p = 0.005) |
| REITs | −0.55 % (t = −1.97, p = 0.054) | −1.90 % (t = −3.22, p = 0.012) |

The published t-statistics treated firm-events as independent. The corrected
ones count each announcement once.

`paper.pdf` is the June 2026 write-up. It still has the old dates and the old
numbers. Where it differs from this README, the README is right.

## TL;DR

Nine announcements, 30 firms. "t" and "p" are event-level: nine event means,
eight degrees of freedom.

| | Mean CAR | t | p |
|------------------------------|-------------:|--------:|--------:|
| Pooled, [−1, +1]             | −0.38 % | −2.06 | 0.073 |
| Pooled, [0, +1]              | −0.06 % | −0.31 | 0.765 |
| Pooled, [0, +5]              | +0.10 % | +0.37 | 0.718 |
| Pooled run-up, [−5, −1]      | **−0.80 %** | **−3.56** | **0.007** |
| Utilities, [−1, +1]          | **−2.13 %** | **−3.86** | **0.005** |
| REITs, [−1, +1]              | **−1.90 %** | **−3.22** | **0.012** |
| Banks, [−1, +1]              | +0.99 % | +1.73 | 0.121 |

- **Announcement day and after: nothing.** The pooled CAR over [0, +1] and
  [0, +5] is within a tenth of a percent of zero.
- **The days before: a fall.** The pooled CAAR is −0.80 % by the close of
  day −1, and it is negative before all nine announcements. This window was
  not one of the three chosen in advance, so read it as a description.
- **Utilities and REITs fall about 2 %** over [−1, +1], around hikes and around
  cuts. With 21 sector tests, none of them survives a Bonferroni correction.
- **The bank gain is not significant** once each announcement counts once.
- **No sector hypothesis is supported.** Signed so that a positive number means
  "as predicted", no sector's mean is distinguishable from zero.
- **All 17 rate changes of the period:** every pooled window is zero, utilities
  still fall (−1.07 %, p = 0.038), and the REIT fall is confined to the cuts.

## Quickstart

```bash
git clone https://github.com/Guannings/fomc-event-study.git
cd fomc-event-study
pip install -r requirements.txt
python event_study.py              # downloads data, saves a snapshot in ./data/, runs
python event_study.py --offline    # re-runs on that snapshot
python -m pytest tests             # needs no download
```

A run takes a few seconds after the download. All outputs land in
`./results/`, overwriting the files already shipped with the repo.

**What is and is not reproducible.** The script downloads live data, and the
downloaded prices and factors are not redistributed here, so a later run can
differ in the last digits if Yahoo Finance revises its adjusted prices. What is
committed is `results/abnormal_returns.csv`, the abnormal return of every
firm on every event day. Every table in this README is rebuilt from that file
by `tests/test_event_study.py`, with no download. The bootstrap seed is fixed.

## What's in this repo

| File | Purpose |
|---|---|
| `event_study.py`           | Reference implementation. Pulls prices and factors, runs the regressions, computes AR/CAR/CAAR, runs every test for both samples, draws the plots. |
| `event_study.R`            | R port of the pooled part (regressions, CAAR path, pooled tests) for the nine-event sample. Checked against Python. |
| `event_study.sas`          | SAS port of the same pooled part. Corrected by reading; **not run** since the corrections. |
| `tests/`                   | Tests of the event dates, the day-0 alignment, the estimation window and the event-level test, and a rebuild of every committed table. Run by CI. |
| `paper.pdf`                | The June 2026 write-up (18 pages). Superseded by this README where they differ; see [Corrections](#corrections-december-2026). |
| `results/`                 | Outputs for the paper's nine events (see below). |
| `results/all17/`           | The same outputs for all 17 rate changes. |
| `results/r/`               | The R port's outputs. |
| `requirements.txt`         | Python dependencies, as minimum versions. |

`results/` contents:

| File | Contents |
|---|---|
| `abnormal_returns.csv`     | AR per (firm, event, t). 270 × 11 rows. Everything else can be rebuilt from it. |
| `betas.csv`                | Per (firm, event) α + 3 β estimates + R². 270 rows. |
| `aar_caar_by_t.csv`        | AAR and CAAR by event time, with an event-level test of each day's AAR and a 95 % band for the CAAR. |
| `car_per_firm_event.csv`   | Firm-event CAR for each of the three test windows. |
| `test_results.csv`         | Pooled tests for the three windows, naive and event-level. |
| `pre_event_drift.csv`      | The same tests for the run-up window [−5, −1]. |
| `split_hike_cut.csv`       | Pooled tests separately for hikes and cuts. |
| `sector_ttests.csv`        | Sector tests by window. |
| `sector_by_direction.csv`  | Sector means on hikes and on cuts. |
| `sector_signed_tests.csv`  | Tests of the sector hypotheses, signed by policy direction. |
| `bootstrap_ci.csv`         | Bootstrap-by-event 95 % CI for each window. |
| `caar_plot.png`            | CAAR path with the 95 % band across announcements. |
| `caar_by_sector.png`       | Sector breakdown of CAAR over the event window. |

## Method

### Sample

Thirty US-listed, large-capitalisation firms hand-picked to span the
cross-section of theoretical interest-rate sensitivity:

| Sector (n) | Hypothesis on AR following a hike | Tickers |
|---|---|---|
| Banks (6)            | AR > 0 (net interest margin) | JPM, BAC, WFC, C, GS, MS |
| REITs (6)            | AR < 0 (bond proxy)           | O, SPG, PLD, EQIX, AMT, WELL |
| Utilities (5)        | AR < 0 (bond proxy)           | NEE, DUK, SO, AEP, EXC |
| Tech (6)             | AR < 0 (long duration)        | AAPL, MSFT, GOOGL, AMZN, NVDA, META |
| Consumer Disc. (3)   | AR < 0                         | HD, NKE, SBUX |
| Industrials (2)      | AR ≲ 0                         | CAT, DE |
| Energy (2)           | control (weak link)            | XOM, CVX |

For rate cuts the predicted signs reverse.

### Events

Every change to the federal funds target range from March 2022 through
December 2025: 11 hikes and 6 cuts. Each date links to the Fed's statement
for that day, which is where the date was checked. Statements are released at
14:00 Eastern time, before the close, so the close-to-close return of day 0
contains the announcement.

| Statement released (t = 0) | Change | New range (%) | In the paper's nine | Note |
|---|---:|:---:|:---:|---|
| [2022-03-16](https://www.federalreserve.gov/newsevents/pressreleases/monetary20220316a.htm) | +25 bp | 0.25–0.50 | yes | First hike of the cycle |
| [2022-05-04](https://www.federalreserve.gov/newsevents/pressreleases/monetary20220504a.htm) | +50 bp | 0.75–1.00 |  |  |
| [2022-06-15](https://www.federalreserve.gov/newsevents/pressreleases/monetary20220615a.htm) | +75 bp | 1.50–1.75 | yes | First +75 bp move since 1994 |
| [2022-07-27](https://www.federalreserve.gov/newsevents/pressreleases/monetary20220727a.htm) | +75 bp | 2.25–2.50 |  |  |
| [2022-09-21](https://www.federalreserve.gov/newsevents/pressreleases/monetary20220921a.htm) | +75 bp | 3.00–3.25 | yes | Third +75 bp move in a row |
| [2022-11-02](https://www.federalreserve.gov/newsevents/pressreleases/monetary20221102a.htm) | +75 bp | 3.75–4.00 |  |  |
| [2022-12-14](https://www.federalreserve.gov/newsevents/pressreleases/monetary20221214a.htm) | +50 bp | 4.25–4.50 |  |  |
| [2023-02-01](https://www.federalreserve.gov/newsevents/pressreleases/monetary20230201a.htm) | +25 bp | 4.50–4.75 |  |  |
| [2023-03-22](https://www.federalreserve.gov/newsevents/pressreleases/monetary20230322a.htm) | +25 bp | 4.75–5.00 | yes | Hike during the SVB stress |
| [2023-05-03](https://www.federalreserve.gov/newsevents/pressreleases/monetary20230503a.htm) | +25 bp | 5.00–5.25 |  |  |
| [2023-07-26](https://www.federalreserve.gov/newsevents/pressreleases/monetary20230726a.htm) | +25 bp | 5.25–5.50 |  | Last hike of the cycle |
| [2024-09-18](https://www.federalreserve.gov/newsevents/pressreleases/monetary20240918a.htm) | −50 bp | 4.75–5.00 | yes | First cut of the cycle |
| [2024-11-07](https://www.federalreserve.gov/newsevents/pressreleases/monetary20241107a.htm) | −25 bp | 4.50–4.75 |  | Thursday meeting (election week) |
| [2024-12-18](https://www.federalreserve.gov/newsevents/pressreleases/monetary20241218a.htm) | −25 bp | 4.25–4.50 | yes | Cut with fewer cuts projected ahead |
| [2025-09-17](https://www.federalreserve.gov/newsevents/pressreleases/monetary20250917a.htm) | −25 bp | 4.00–4.25 | yes | First cut of 2025 |
| [2025-10-29](https://www.federalreserve.gov/newsevents/pressreleases/monetary20251029a.htm) | −25 bp | 3.75–4.00 | yes |  |
| [2025-12-10](https://www.federalreserve.gov/newsevents/pressreleases/monetary20251210a.htm) | −25 bp | 3.50–3.75 | yes |  |

The paper used nine of the 17 (four hikes, five cuts). They were picked by
hand and the rule was never written down, so every result is also reported
for all 17. The two rate changes made in 2026 fall outside the study period.

### Factor model and event windows

For each (firm *i*, event *e*) pair, factor loadings are estimated by OLS on
the trading-day window τ ∈ [−250, −30] relative to the event day t = 0, both
ends included (221 trading days):

$$R_{i,\tau} - RF_\tau = \alpha_{i,e} + \beta^{MKT}_{i,e}\,(MKT - RF)_\tau + \beta^{SMB}_{i,e}\,SMB_\tau + \beta^{HML}_{i,e}\,HML_\tau + \varepsilon_{i,\tau}$$

That gives roughly one calendar year of returns, ending about six weeks
before the event. With 30 firms × 9 events the procedure runs 270 separate
OLS regressions (510 for the 17-event sample). With rate changes at
consecutive meetings, an estimation window usually contains earlier FOMC days.

Expected returns on the event window [−5, +5] are then constructed by applying
the estimated betas to the event-window factor realisations:

$$\widehat{E[R_{i,t}]} = RF_t + \hat\alpha_{i,e} + \hat\beta^{MKT}_{i,e}\,(MKT - RF)_t + \hat\beta^{SMB}_{i,e}\,SMB_t + \hat\beta^{HML}_{i,e}\,HML_t$$

Abnormal returns and cumulative abnormal returns follow as
AR<sub>i,t</sub> = R<sub>i,t</sub> − Ê[R<sub>i,t</sub>] and
CAR<sub>i</sub>(τ₁, τ₂) = Σ AR<sub>i,t</sub> over t ∈ [τ₁, τ₂].

### Test windows

Three windows were chosen in advance: [−1, +1] for the immediate reaction,
[0, +1] for the announcement day plus one, and [0, +5] for a delayed reaction
or drift. The run-up window [−5, −1] was added in December 2026, after the
CAAR path had been seen; it is reported separately for that reason.

### Inference

Every mean is tested twice.

- **Naive.** A one-sample t-test over firm-events, as in the paper. It treats
  270 firm-events as 270 independent observations.
- **Event level.** The firms are first averaged within each announcement, and
  the t-test is run on those nine means, with eight degrees of freedom.

On an announcement day every firm is hit by the same news, so the second test
is the appropriate one. The first is kept so the size of the difference is
visible: it is small for the pooled means and large for the sectors, where
six banks or five utilities move together. A bootstrap that resamples whole
announcements is reported as a third check.

### Data sources

- **Prices**: Yahoo Finance via `yfinance`. Daily adjusted close from
  2021-01-01 through 2026-06-13. The early start gives the 250 trading days of
  history the first event needs.
- **Factors**: [Kenneth French's Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html)
  at Dartmouth Tuck. Daily research factors (Mkt-RF, SMB, HML, RF). The factor
  series is published in **percent** and is divided by 100 before merging with
  returns.
- **FOMC dates**: the release date printed on each statement at
  federalreserve.gov, cross-checked against the FOMC calendar. The open
  market operations table lists the day after.

## Results

Unless a table says otherwise, results are for the paper's nine announcements.

### Aggregate CAAR trajectory

Median R² across the 270 regressions is 0.427 (from 0.02 to 0.82; the
median is 0.16 for utilities and 0.64 for banks).

| t | AAR | Event-level p | CAAR | 95 % band for the CAAR |
|---:|---:|---:|---:|:---:|
| −5 | +0.00 % | 0.995 | +0.00 % | [−0.23 %, +0.23 %] |
| −4 | −0.14 % | 0.208 | −0.14 % | [−0.45 %, +0.17 %] |
| −3 | −0.10 % | 0.167 | −0.24 % | [−0.63 %, +0.14 %] |
| −2 | −0.24 % | 0.043 | −0.48 % | [−0.98 %, +0.02 %] |
| −1 | −0.32 % | 0.017 | −0.80 % | [−1.32 %, −0.28 %] |
| 0 | −0.05 % | 0.716 | −0.85 % | [−1.36 %, −0.35 %] |
| +1 | −0.01 % | 0.921 | −0.86 % | [−1.45 %, −0.27 %] |
| +2 | +0.16 % | 0.116 | −0.71 % | [−1.32 %, −0.09 %] |
| +3 | −0.15 % | 0.211 | −0.86 % | [−1.56 %, −0.15 %] |
| +4 | +0.07 % | 0.370 | −0.79 % | [−1.60 %, +0.02 %] |
| +5 | +0.09 % | 0.318 | −0.70 % | [−1.43 %, +0.02 %] |

The path falls from day −4 to day −1 and is flat afterwards. The two days
before the announcement carry most of it: −0.24 % on day −2 (p = 0.043) and
−0.32 % on day −1 (p = 0.017). The announcement day itself is −0.05 %
(p = 0.716).

The three windows chosen in advance:

| Window | Mean CAR | Naive t (p) | Event-level t (p) | Events with CAR > 0 | Event-level 95 % CI |
|---|---:|---:|---:|:---:|:---:|
| [−1, +1] | −0.38 % | −2.28 (0.023) | −2.06 (0.073) | 2 of 9 | [−0.81 %, +0.05 %] |
| [0, +1] | −0.06 % | −0.44 (0.658) | −0.31 (0.765) | 3 of 9 | [−0.53 %, +0.40 %] |
| [0, +5] | +0.10 % | +0.45 (0.651) | +0.37 (0.718) | 5 of 9 | [−0.50 %, +0.69 %] |

Over [0, +1] and [0, +5] the mean is close to zero under either test. Over
[−1, +1] it is negative and borderline, and most of it comes from day −1.

The run-up, tested instead of narrated:

| Sample | Mean CAR, [−5, −1] | Naive t (p) | Event-level t (p) | Events with CAR > 0 |
|---|---:|---:|---:|:---:|
| All announcements | −0.80 % | −4.35 (<0.001) | −3.56 (0.007) | 0 of 9 |
| Hikes | −1.24 % | −3.78 (<0.001) | −3.27 (0.047) | 0 of 4 |
| Cuts | −0.45 % | −2.26 (0.025) | −2.68 (0.055) | 0 of 5 |

The average firm is below its benchmark before every one of the nine
announcements. Two cautions apply. The window was picked after looking at the
path, and "abnormal" is relative to a three-factor model whose loadings were
estimated a year earlier. It is a pattern worth testing on other data, not an
established effect. With all 17 rate changes the run-up is −0.47 %
(p = 0.052).

### Sector tests

Sector mean CAR with event-level tests. Stars: \*\*\* p < 0.01, \*\* p < 0.05, \* p < 0.10.

| Sector | [−1, +1] mean | t (p) | [0, +1] mean | t (p) | [0, +5] mean | t (p) |
|---|---:|---:|---:|---:|---:|---:|
| Banks | +0.99 % | +1.73 (0.121) | +1.01 % | +1.78 (0.114) | +1.08 % | +1.44 (0.189) |
| Industrials | +1.60 %\* | +2.25 (0.054) | +1.72 %\* | +2.19 (0.060) | +1.42 % | +1.09 (0.309) |
| Tech | +0.66 % | +1.82 (0.107) | +0.30 % | +0.94 (0.373) | −0.43 % | −1.10 (0.302) |
| Consumer Disc. | −0.49 % | −0.84 (0.424) | −0.35 % | −0.73 (0.485) | −0.10 % | −0.11 (0.913) |
| Energy | −0.53 % | −0.71 (0.497) | −0.41 % | −0.85 (0.419) | −0.59 % | −0.62 (0.554) |
| REITs | −1.90 %\*\* | −3.22 (0.012) | −1.00 % | −1.81 (0.108) | −0.09 % | −0.10 (0.922) |
| Utilities | −2.13 %\*\*\* | −3.86 (0.005) | −1.06 %\*\* | −2.98 (0.018) | −0.36 % | −0.43 (0.678) |

Utilities and REITs lose about 2 % over [−1, +1]. Three of the 21 tests are
below 5 %. The smallest p-value is 0.005, against a Bonferroni threshold of
0.0024 for 21 tests, so none of them survives a correction for multiple
comparisons.

### Hikes and cuts by sector

The hypotheses are directional: a sector that falls on a hike should rise on
a cut. So the sector means are split by direction, window [−1, +1]:

| Sector | Hikes: mean | events > 0 | Cuts: mean | events > 0 | Naive t, pooled | Event-level t, pooled (p) |
|---|---:|:---:|---:|:---:|---:|---:|
| Banks | +1.61 % | 3 of 4 | +0.50 % | 3 of 5 | +3.35 | +1.73 (0.121) |
| Industrials | +0.25 % | 2 of 4 | +2.69 % | 5 of 5 | +2.00 | +2.25 (0.054) |
| Tech | +0.96 % | 3 of 4 | +0.41 % | 4 of 5 | +1.87 | +1.82 (0.107) |
| Consumer Disc. | −0.38 % | 1 of 4 | −0.58 % | 2 of 5 | −1.12 | −0.84 (0.424) |
| Energy | −1.19 % | 2 of 4 | +0.01 % | 3 of 5 | −0.98 | −0.71 (0.497) |
| REITs | −1.28 % | 1 of 4 | −2.40 % | 0 of 5 | −5.65 | −3.22 (0.012) |
| Utilities | −3.05 % | 0 of 4 | −1.40 % | 1 of 5 | −6.61 | −3.86 (0.005) |

Utilities fall around hikes (−3.05 %, 0 of 4 events positive) and around cuts
(−1.40 %, 1 of 5). REITs do the same (−1.28 % and −2.40 %). Banks rise
around both (+1.61 % and +0.50 %). None of the three reverses. The naive column shows
why the paper found banks significant: +3.35 with 54 firm-events treated as
independent, +1.73 with nine.

To test the hypotheses directly, each CAR is given a positive sign when it
has the predicted direction for that sector and that policy move, and a
negative sign otherwise. A positive mean supports the hypothesis:

| Sector | Predicted on a hike | Signed mean CAR, [−1, +1] | Events as predicted | Event-level t (p) |
|---|:---:|---:|:---:|---:|
| Banks | AR > 0 | +0.44 % | 5 of 9 | +0.67 (0.520) |
| REITs | AR < 0 | −0.77 % | 3 of 9 | −0.90 (0.396) |
| Utilities | AR < 0 | +0.58 % | 5 of 9 | +0.63 (0.544) |
| Tech | AR < 0 | −0.20 % | 5 of 9 | −0.47 (0.652) |
| Consumer Disc. | AR < 0 | −0.15 % | 5 of 9 | −0.25 (0.808) |
| Industrials | AR < 0 | +1.39 % | 7 of 9 | +1.81 (0.109) |

No sector's signed mean is distinguishable from zero (smallest p = 0.109).
The sectors do move around FOMC announcements, but not in the way the
direction of the rate change predicts.

### Hike vs cut subsamples, pooled

| Subsample | Window | Mean CAR | Naive t (p) | Event-level t (p) | Events with CAR > 0 |
|---|---|---:|---:|---:|:---:|
| Hikes | [−1, +1] | −0.35 % | −1.37 (0.174) | −0.79 (0.485) | 2 of 4 |
| Hikes | [0, +1] | +0.11 % | +0.59 (0.556) | +0.30 (0.782) | 2 of 4 |
| Hikes | [0, +5] | +0.03 % | +0.08 (0.936) | +0.05 (0.962) | 1 of 4 |
| Cuts | [−1, +1] | −0.41 % | −1.83 (0.069) | −4.70 (0.009) | 0 of 5 |
| Cuts | [0, +1] | −0.20 % | −1.01 (0.315) | −0.91 (0.414) | 1 of 5 |
| Cuts | [0, +5] | +0.15 % | +0.59 (0.558) | +0.70 (0.520) | 4 of 5 |

Around the five cuts the pooled CAR over [−1, +1] is −0.41 % and negative
every time (p = 0.009); with all six cuts of the period it is −0.52 %
(p = 0.012). This is one of six tests in the table, and it rests on five
events. Around the hikes nothing stands out.

### Bootstrap-by-event robustness

Whole announcements are resampled with replacement (2 000 replications):

| Window | Point estimate | Bootstrap 95 % CI | Bootstrap SE | Naive SE | Ratio |
|---|---:|:---:|---:|---:|---:|
| [−1, +1] | −0.38 % | [−0.74 %, −0.03 %] | 0.181 % | 0.168 % | 1.08 |
| [0, +1] | −0.06 % | [−0.42 %, +0.34 %] | 0.195 % | 0.142 % | 1.38 |
| [0, +5] | +0.10 % | [−0.37 %, +0.61 %] | 0.249 % | 0.212 % | 1.17 |

The bootstrap standard error is 1.08 to 1.38 times the naive one for the
pooled means. For [−1, +1] the interval just excludes zero; for the two
windows that start on the announcement day it contains zero comfortably.

### All 17 rate changes

The same analysis on every change to the target range in the period (510
firm-events, 17 event means, 16 degrees of freedom).

| Window | Mean CAR | Naive t (p) | Event-level t (p) | Events with CAR > 0 | Event-level 95 % CI |
|---|---:|---:|---:|:---:|:---:|
| [−1, +1] | −0.12 % | −0.90 (0.369) | −0.71 (0.491) | 7 of 17 | [−0.48 %, +0.24 %] |
| [0, +1] | +0.15 % | +1.34 (0.182) | +1.09 (0.293) | 8 of 17 | [−0.14 %, +0.44 %] |
| [0, +5] | +0.13 % | +0.79 (0.429) | +0.64 (0.532) | 9 of 17 | [−0.30 %, +0.57 %] |

| Sample | Mean CAR, [−5, −1] | Naive t (p) | Event-level t (p) | Events with CAR > 0 |
|---|---:|---:|---:|:---:|
| All announcements | −0.47 % | −2.79 (0.005) | −2.10 (0.052) | 3 of 17 |
| Hikes | −0.37 % | −1.62 (0.105) | −1.14 (0.280) | 3 of 11 |
| Cuts | −0.65 % | −2.84 (0.005) | −2.68 (0.044) | 0 of 6 |

Sectors, window [−1, +1]:

| Sector | Hikes: mean | events > 0 | Cuts: mean | events > 0 | Naive t, pooled | Event-level t, pooled (p) |
|---|---:|:---:|---:|:---:|---:|---:|
| Banks | +0.51 % | 5 of 11 | +1.15 % | 4 of 6 | +3.20 | +1.55 (0.141) |
| Industrials | −0.23 % | 6 of 11 | +1.57 % | 5 of 6 | +0.63 | +0.52 (0.610) |
| Tech | +0.97 % | 6 of 11 | +0.13 % | 4 of 6 | +1.85 | +1.43 (0.172) |
| Consumer Disc. | −0.69 % | 3 of 11 | −1.08 % | 2 of 6 | −2.20 | −1.96 (0.068) |
| Energy | −0.68 % | 6 of 11 | −0.01 % | 3 of 6 | −1.26 | −0.93 (0.367) |
| REITs | +0.31 % | 7 of 11 | −2.53 % | 0 of 6 | −2.32 | −1.26 (0.225) |
| Utilities | −0.76 % | 6 of 11 | −1.62 % | 1 of 6 | −4.13 | −2.26 (0.038) |

With all 17 events every pooled window is indistinguishable from zero, and
only one sector test is below 5 %: utilities over [−1, +1], −1.07 % (p = 0.038).
The REIT result changes character. REITs lose 2.53 % around the six cuts, every
time, and gain 0.31 % on average around the eleven hikes. That is the
opposite of the bond-proxy hypothesis, under which a cut should help them:
their signed mean is −1.09 % (p = 0.046). Banks are +0.74 % (p = 0.141).

Where the nine and the 17 disagree, the nine should not be trusted: they are
a hand-picked subset.

## Sector breakdown plot

<p align="center">
  <img src="results/caar_by_sector.png" alt="CAAR by sector, FOMC rate decisions, t = -5 to +5" width="900">
</p>

## Sample output

The nine-event part of a run:

```
$ python event_study.py --offline
Read snapshot: prices 2021-01-04 -> 2026-06-12, factors to 2026-06-12
Panel: 2021-01-05 -> 2026-06-12 (1366 trading days)

=== Sample 'paper': 9 announcements (4 hikes, 5 cuts) ===
Running 270 FF3 estimations + event-window AR computations...
  Successful regressions: 270 / 270
  Estimation observations per regression: 221 to 221
  Median R^2: 0.427

CAAR trajectory (in percent):
       AAR    CAAR
t
-5  0.0007  0.0007
-4 -0.1412 -0.1405
-3 -0.1034 -0.2439
-2 -0.2359 -0.4798
-1 -0.3202 -0.8000
 0 -0.0530 -0.8531
 1 -0.0097 -0.8627
 2  0.1566 -0.7061
 3 -0.1525 -0.8586
 4  0.0689 -0.7897
 5  0.0857 -0.7040

Pooled tests (mean CAR in percent; 'naive' treats firm-events as independent, 'event' counts each announcement once):
  [-1,1]   mean = -0.3829%   naive t = -2.279 (p = 0.0235, N = 270)   event t = -2.061 (p = 0.0733, 9 events)
  [0,1]    mean = -0.0627%   naive t = -0.442 (p = 0.6585, N = 270)   event t = -0.310 (p = 0.7647, 9 events)
  [0,5]    mean = +0.0960%   naive t = +0.452 (p = 0.6514, N = 270)   event t = +0.374 (p = 0.7178, 9 events)

Hike vs cut split:
  hike  [-1,1]   mean = -0.3500%   naive t = -1.367 (p = 0.1741)   event t = -0.795 (p = 0.4848, 4 events)
  hike  [0,1]    mean = +0.1143%   naive t = +0.591 (p = 0.5560)   event t = +0.302 (p = 0.7824, 4 events)
  hike  [0,5]    mean = +0.0288%   naive t = +0.081 (p = 0.9358)   event t = +0.051 (p = 0.9624, 4 events)
  cut   [-1,1]   mean = -0.4092%   naive t = -1.832 (p = 0.0690)   event t = -4.698 (p = 0.0093, 5 events)
  cut   [0,1]    mean = -0.2043%   naive t = -1.008 (p = 0.3150)   event t = -0.910 (p = 0.4143, 5 events)
  cut   [0,5]    mean = +0.1498%   naive t = +0.587 (p = 0.5582)   event t = +0.704 (p = 0.5200, 5 events)

Sector tests, window [-1,+1]:
  Industrials     mean = +1.605%   naive t = +2.00 (p = 0.0621)   event t = +2.25 (p = 0.0545) *
  Banks           mean = +0.994%   naive t = +3.35 (p = 0.0015)   event t = +1.73 (p = 0.1214)
  Tech            mean = +0.656%   naive t = +1.87 (p = 0.0667)   event t = +1.82 (p = 0.1065)
  Consumer Disc.  mean = -0.494%   naive t = -1.12 (p = 0.2722)   event t = -0.84 (p = 0.4242)
  Energy          mean = -0.527%   naive t = -0.98 (p = 0.3415)   event t = -0.71 (p = 0.4968)
  REITs           mean = -1.900%   naive t = -5.65 (p = 0.0000)   event t = -3.22 (p = 0.0123) **
  Utilities       mean = -2.132%   naive t = -6.61 (p = 0.0000)   event t = -3.86 (p = 0.0048) ***

Sector hypotheses, signed so that a positive mean is as predicted, window [-1,+1]:
  Banks           predicted on a hike: AR > 0   signed mean = +0.441%   as predicted in 5 of 9 events   event t = +0.67 (p = 0.5195)
  REITs           predicted on a hike: AR < 0   signed mean = -0.765%   as predicted in 3 of 9 events   event t = -0.90 (p = 0.3957)
  Utilities       predicted on a hike: AR < 0   signed mean = +0.577%   as predicted in 5 of 9 events   event t = +0.63 (p = 0.5443)
  Tech            predicted on a hike: AR < 0   signed mean = -0.198%   as predicted in 5 of 9 events   event t = -0.47 (p = 0.6522)
  Consumer Disc.  predicted on a hike: AR < 0   signed mean = -0.153%   as predicted in 5 of 9 events   event t = -0.25 (p = 0.8083)
  Industrials     predicted on a hike: AR < 0   signed mean = +1.387%   as predicted in 7 of 9 events   event t = +1.81 (p = 0.1085)

Bootstrap-by-event 95% CI (2000 replications):
  [-1,1]   point = -0.3829%   CI = [-0.7420%, -0.0275%]   SE bootstrap / naive = 1.08
  [0,1]    point = -0.0627%   CI = [-0.4181%, +0.3438%]   SE bootstrap / naive = 1.38
  [0,5]    point = +0.0960%   CI = [-0.3716%, +0.6122%]   SE bootstrap / naive = 1.17

Run-up before the announcement, window [-5,-1]:
  all   mean = -0.8000%   naive t = -4.346 (p = 0.0000)   event t = -3.555 (p = 0.0075, 9 events)
  hike  mean = -1.2362%   naive t = -3.776 (p = 0.0003)   event t = -3.274 (p = 0.0466, 4 events)
  cut   mean = -0.4511%   naive t = -2.261 (p = 0.0252)   event t = -2.683 (p = 0.0551, 5 events)

Generating plots...
  Wrote results/caar_plot.png
  Wrote results/caar_by_sector.png
```

## Multi-language ports

Python is the reference implementation.

### R

`event_study.R` re-implements the pooled part for the nine-event sample: the
270 regressions, the AAR/CAAR path and the pooled tests, naive and
event-level. It does not do the sector tests, the hike/cut split, the
bootstrap or the 17-event sample.

If `data/prices.csv` and `data/ff3.csv` exist (the Python script writes
them), R reads them, so both languages run on identical inputs. Run that way,
every number R produces agrees with Python to within 1e-11: the 270 alphas,
betas and R², the CAAR path, and the test statistics. Its outputs are
committed in `results/r/` and a test compares them with the Python outputs.

```bash
python event_study.py     # writes the snapshot in ./data/
Rscript event_study.R     # writes ./results/r/
```

Install dependencies once with
`install.packages(c("quantmod", "data.table", "ggplot2", "scales"))`.
Without a snapshot the script downloads prices with `quantmod`.

### SAS

`event_study.sas` covers the same pooled part. It reads `data/prices_long.csv`
and `data/ff3.csv`, which the Python script writes. Estimation uses `PROC REG`
inside a macro loop over the 270 (firm × event) pairs; tests use `PROC TTEST`;
plots use `PROC SGPLOT`.

**It has not been run since the December 2026 corrections.** No SAS session
was available, so the fixes were made by reading the program: the event
dates, the sort order before `PROC TRANSPOSE`, the date literal, the
`RSQUARE` option, an invalid `PROC APPEND` step, and macro arguments
containing commas. Treat it as a draft until a log shows that it runs.

```sas
%let work_dir = /path/to/fomc-event-study;
%include "&work_dir./event_study.sas";
```

Edit the `%let work_dir = ...` line at the top of `event_study.sas` to point
at the repo root before running.

## Caveats and known limitations

- **Nine events, picked by hand.** Results for all 17 changes are given next
  to them. With nine event means, an effect has to be roughly 60 to 80 basis
  points to be detected 80 % of the time; with 17, roughly 40 to 60.
- **Many tests.** Three windows, two directions, seven sectors and a run-up
  window. A few p-values below 5 % are expected by chance, and none of the
  sector results survives a Bonferroni correction.
- **The run-up window was chosen after the fact.**
- **Surprise component not extracted.** All rate changes are treated
  symmetrically. Following Kuttner (2001), a Fed-funds-futures-derived
  surprise measure would let the specification regress AR on the policy
  surprise itself. A natural first step is to test whether the utility and
  REIT moves line up with the change in Treasury yields on the day rather
  than with the direction of the policy rate.
- **Market-wide event caveat.** The market factor MKT − RF reacts to the
  FOMC announcement itself, so part of the systematic Fed-news impact is
  absorbed into the regression rather than surviving into AR. What's left in
  AR is the *differential* reaction relative to the FF3 benchmark. The pooled
  CAAR should not be read as the absolute equity-market response to Fed news.
- **Overlapping estimation windows.** Rate changes at consecutive meetings
  mean one event's estimation window contains earlier announcements.
- **Survivorship bias.** All 30 firms were continuously listed through
  2021–2026 by construction.
- **Data are not pinned.** See [Quickstart](#quickstart).

## Future work

- Regress CAR on a policy-surprise measure (the announcement-day change in
  the two-year Treasury yield, or a futures-based surprise), interacted with
  sector and clustered by announcement.
- Extend the window back through the 2015–2018 hikes and the 2019 cuts, so
  the directional comparison rests on more than a handful of events.
- High-frequency intraday version: 30-minute equity reactions to the
  14:00 ET statement release, which would identify the immediate
  market-wide response without the differential-reaction absorption.
- Run the SAS port and add its log.

## License

[MIT](LICENSE).

====================================================================================

# Disclaimer and Terms of Use

**1. Educational Purpose Only**

This software is for educational and research purposes only and was developed
as a final project for an Investments course by PARVAUX, a Public Finance and Economics double
major at National Chengchi University (NCCU). It is not intended to be a
source of financial advice, and the author is not a registered financial
advisor or licensed securities professional. The event-study methodology
implemented here — Fama–French 3-factor expected returns, OLS estimation
windows, cumulative abnormal returns, one-sample t-tests, sector splits, and
event-clustered bootstrapping — is a demonstration of standard empirical
asset-pricing techniques and should not be construed as a recommendation to
buy, sell, hold, or short any specific security or sector.

**2. No Financial Advice**

Nothing in this repository constitutes professional financial, legal, or tax
advice. Investment decisions should be made based on your own research and
consultation with a qualified financial professional in your jurisdiction.
The empirical findings reported here are properties of a specific 2022–2025
sample under a specific factor-model specification and do not generalise
without further work.

**3. Statistical Caveats**

- A non-rejection of the null is not evidence that the null is true. The
  pooled tests have limited power against effects smaller than roughly 60 bp.
- Firms on the same announcement day share a common shock. The event-level
  tests and the bootstrap address this; the naive tests reported next to
  them do not.
- The Fama–French three-factor model captures market, size, and value
  exposures but not momentum, profitability, investment, or liquidity. Any
  systematic factor exposure not in the model contaminates the abnormal
  returns.
- The FOMC sample combines hikes and cuts, and cycle composition matters
  for any claim about a "typical" FOMC reaction.

**4. Data Provider Reliability**

The author has no affiliation with Yahoo Finance, Kenneth French, the
Federal Reserve Board, or any other data provider cited above and assumes
no responsibility for outages, incorrect data, API breaking changes, or
rate-limit denials originating from those services. The `yfinance` library
is a third-party wrapper around Yahoo Finance's unofficial endpoints and
may break at any time; Kenneth French's research factors are updated on a
schedule the author does not control.

**5. "AS-IS" SOFTWARE WARRANTY**

**THIS SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS
OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE, AND NON-INFRINGEMENT. IN NO EVENT SHALL
THE AUTHOR OR COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES, OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT, OR OTHERWISE, ARISING
FROM, OUT OF, OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
DEALINGS IN THE SOFTWARE.**

**BY USING THIS SOFTWARE, YOU AGREE TO ASSUME ALL RISKS ASSOCIATED WITH
YOUR INVESTMENT, RESEARCH, OR REPLICATION DECISIONS, RELEASING THE AUTHOR
(PARVAUX) FROM ANY LIABILITY REGARDING YOUR FINANCIAL OUTCOMES OR ACADEMIC
USES OF THE METHODS, FINDINGS, OR CODE PRESENTED.**

====================================================================================
