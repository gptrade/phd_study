"""Offline tests for 08_build_panel.py on synthetic data.

Run:  python -m pytest 02_data_collection/code/test_panel.py -q
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("panel", HERE / "08_build_panel.py")
panel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(panel)

DAYS = pd.bdate_range("2025-06-02", "2026-03-31")


def test_secd_returns_total_return_and_drops_future_rows():
    secd = pd.DataFrame({"gvkey": "001690", "datadate": ["2026-01-02", "2026-01-05", "2026-01-06", "2026-12-21"],
                         "prccd": [100.0, 50.0, 55.0, 60.0], "ajexdi": [1.0, 0.5, 0.5, 0.5],
                         "trfd": [1.0, 1.0, 1.01, 1.0], "cshtrd": [1, 2, 3, 4]})
    r, dropped = panel.secd_returns(secd, pd.Timestamp("2026-12-14"))
    assert dropped == 1 and len(r) == 3
    assert abs(r.ret.iloc[1]) < 1e-12                       # 2-for-1 split: no return
    assert abs(r.ret.iloc[2] - (55 * 1.01 / 50 - 1)) < 1e-12


def test_combine_switches_to_compustat_after_crsp_and_checks_overlap():
    links = pd.DataFrame({"permno": [14593], "gvkey": ["001690"]})
    crsp = pd.DataFrame({"permno": 14593, "date": DAYS[:150], "ret": np.linspace(-.01, .01, 150),
                         "prc": -10.0, "vol": 1.0})
    secd_r = pd.DataFrame({"gvkey": "001690", "date": DAYS, "ret": np.r_[np.linspace(-.01, .01, 150),
                           np.zeros(len(DAYS) - 150)], "prc": 10.0, "vol": 1.0})
    out, check, last = panel.combine_returns(crsp, secd_r, links)
    assert last == DAYS[149] and len(out) == len(DAYS)
    assert (out[out.date <= last].source == "crsp").all() and (out[out.date > last].source == "compustat").all()
    assert check["corr"].iloc[0] > 0.999 and (out.prc > 0).all()


def daily_and_ff(event_jump=0.05):
    rng = np.random.default_rng(1)
    d = pd.DataFrame({"gvkey": "001690", "date": DAYS, "ret": rng.normal(0, .01, len(DAYS)),
                      "prc": 100.0, "vol": 1000.0})
    i0 = DAYS.get_loc(pd.Timestamp("2025-11-03"))
    d.loc[i0, "ret"] += event_jump
    d.loc[[i0, i0 + 1], "vol"] = 3000.0
    ff = pd.DataFrame({"date": DAYS, "mktrf": 0.0, "rf": 0.0})
    return d, ff


def test_market_measures_event_window():
    d, ff = daily_and_ff()
    docs = pd.DataFrame({"accession": ["a1"], "gvkey": ["001690"], "filing_date": [pd.Timestamp("2025-11-01")]})  # Saturday
    m = panel.market_measures(docs, d, ff).iloc[0]
    assert m.event_date == pd.Timestamp("2025-11-03")           # next trading day
    assert m.car_m1p1 > 0.03 and abs(m.abvol_0p1 - np.log(3)) < 1e-9 and m.prc_m1 == 100


def test_ff_in_percent_is_rescaled():
    d, ff = daily_and_ff(0)
    ff["mktrf"] = 2.0                                            # percent
    docs = pd.DataFrame({"accession": ["a1"], "gvkey": ["001690"], "filing_date": [pd.Timestamp("2025-11-03")]})
    m = panel.market_measures(docs, d, ff).iloc[0]
    assert -0.08 < m.car_m1p1 < -0.03                            # 3 days x 2% subtracted, not 600%


def test_analyst_measures_next_quarter_window():
    det = pd.DataFrame({
        "ticker": "AAPL", "fpi": "6", "analys": [1, 2, 1, 2, 3, 9],
        "fpedats": ["2025-12-31"] * 5 + ["2025-09-30"],
        "anndats": ["2025-10-01", "2025-10-05", "2025-11-05", "2025-11-06", "2025-11-07", "2025-11-05"],
        "value": [2.00, 2.10, 2.20, 2.40, 2.30, 9.99]})
    act = pd.DataFrame({"ticker": "AAPL", "pends": ["2025-12-31"], "pdicity": ["QTR"], "value": [2.50]})
    docs = pd.DataFrame({"accession": ["a1"], "ibes_ticker": ["AAPL"], "prc_m1": [100.0],
                         "filing_date": ["2025-10-30"], "period_end": ["2025-09-27"]})
    a = panel.analyst_measures(docs, det, act).iloc[0]
    assert a.target_fpedats == pd.Timestamp("2025-12-31")       # not the quarter just reported
    assert a.n_analysts_pre == 2 and a.n_analysts_post == 3
    assert abs(a.ferr_post - abs(2.30 - 2.50) / 100) < 1e-12
    assert a.rev_share == 1.0 and abs(a.abs_rev - 0.25 / 100) < 1e-12
    assert abs(a.disp_post - pd.Series([2.2, 2.4, 2.3]).std() / 100) < 1e-12


def test_controls_match_quarter_near_period_end():
    fq = pd.DataFrame({"gvkey": "001690", "datadate": ["2025-06-30", "2025-09-30"], "rdq": ["2025-07-31", "2025-10-30"],
                       "atq": [100.0, 200.0], "cshoq": [10.0, 10.0], "prccq": [5.0, 6.0], "ceqq": [20.0, 30.0],
                       "ibq": [-1.0, 4.0], "xrdq": [None, 2.0], "saleq": [50.0, 40.0], "dlttq": [10.0, 10.0], "dlcq": [None, 10.0]})
    docs = pd.DataFrame({"accession": ["a1"], "gvkey": ["001690"], "period_end": ["2025-09-27"]})
    c = panel.controls(docs, fq).iloc[0]
    assert c.datadate == pd.Timestamp("2025-09-30") and abs(c["size"] - np.log(200)) < 1e-12
    assert c.lev == 0.1 and c.roa == 0.02 and c.loss == 0 and c.mtb == 2.0 and c.rd_sales == 0.05


def test_controls_survive_parquet_string_types(tmp_path):
    """pandas 3: text read from parquet is a different string type; merge_asof must still work."""
    fq = pd.DataFrame({"gvkey": ["001690"], "datadate": [pd.Timestamp("2025-09-30")], "rdq": ["2025-10-30"],
                       "atq": [200.0], "cshoq": [10.0], "prccq": [6.0], "ceqq": [30.0], "ibq": [4.0],
                       "xrdq": [2.0], "saleq": [40.0], "dlttq": [10.0], "dlcq": [10.0]})
    fq.to_parquet(tmp_path / "fq.parquet")
    fq = pd.read_parquet(tmp_path / "fq.parquet")
    docs = pd.DataFrame({"accession": ["a1", "a2"], "gvkey": pd.array(["001690", None], dtype="string"),
                         "period_end": ["2025-09-27", "2025-09-27"]})
    c = panel.controls(docs, fq).set_index("accession")
    assert c.loc["a1", "lev"] == 0.1 and "a2" not in c.index


def test_pre_forecasts_labelled_two_quarters_ahead_are_used():
    """Before the release, next quarter is fpi 7; after it, fpi 6. Both count."""
    det = pd.DataFrame({"ticker": "AAPL", "fpi": ["7", "7", "6", "6"], "analys": [1, 2, 1, 2],
                        "fpedats": ["2025-12-31"] * 4,
                        "anndats": ["2025-10-01", "2025-10-05", "2025-11-01", "2025-11-02"],
                        "value": [2.00, 2.10, 2.20, 2.10]})
    act = pd.DataFrame({"ticker": "AAPL", "pends": ["2025-12-31"], "pdicity": ["QTR"], "value": [2.2]})
    docs = pd.DataFrame({"accession": ["er"], "ibes_ticker": ["AAPL"], "prc_m1": [100.0],
                         "filing_date": ["2025-10-30"], "period_end": ["2025-09-27"]})
    a = panel.analyst_measures(docs, det, act).iloc[0]
    assert a.n_analysts_pre == 2 and a.rev_share == 1.0
    assert abs(a.abs_rev - 0.10 / 100) < 1e-12 and pd.notna(a.disp_pre)
