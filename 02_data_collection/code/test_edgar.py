"""Offline tests for the EDGAR helpers (no network).

    python -m pytest 02_data_collection/code
"""
import importlib.util
import os
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("SEC_USER_AGENT", "Test test@example.com")


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace(".py", ""), HERE / name)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_exhibit_991_choice():
    m = load("03_download_filings.py")
    names = ["0000320193-24-000120-index.htm", "a8-kex991q4202409282024.htm",
             "a8-kex992q4202409282024.htm", "R1.htm"]
    assert m.exhibit_991(names) == "a8-kex991q4202409282024.htm"
    assert m.exhibit_991(["msft-ex99_1.htm", "msft-8k.htm"]) == "msft-ex99_1.htm"
    assert m.exhibit_991(["d123dex991.htm"]) == "d123dex991.htm"
    assert m.exhibit_991(["ex-99.htm"]) == "ex-99.htm"
    assert m.exhibit_991(["form8k.htm"]) is None


def test_filing_selection_window():
    m = load("02_build_filing_list.py")
    s = pd.DataFrame({
        "form": ["10-K", "10-K", "10-Q", "10-Q", "8-K", "8-K", "10-K/A", "8-K"],
        "reportDate": ["2018-12-31", "2019-12-31", "2026-09-30", "2026-12-31",
                       "2024-01-30", "2024-01-30", "2020-12-31", "2026-12-15"],
        "filingDate": ["2019-02-01", "2020-02-01", "2026-10-30", "2027-02-01",
                       "2024-01-30", "2024-02-15", "2021-03-01", "2026-12-15"],
        "items": ["", "", "", "", "2.02,9.01", "5.02", "", "2.02"],
    })
    got = m.select(s)
    assert list(got.doc_type) == ["10-K", "10-Q", "ER"]


def test_float_dates_on_any_fiscal_calendar():
    m = load("01_select_sample.py")
    facts = {"units": {"USD": [
        {"end": "2020-12-31", "val": 1.2e12, "form": "10-K"},
        {"end": "2021-12-31", "val": 2.0e12, "form": "10-K"},   # Microsoft-style date
        {"end": "2022-12-31", "val": 1.6e12, "form": "10-K"},   # after ChatGPT: ignored
        {"end": "2022-06-30", "val": 9.9e12, "form": "10-Q"},   # not an annual report
    ]}}
    assert m.latest_value(facts) == ("2021-12-31", 2.0e12)
    nvda = {"units": {"USD": [{"end": "2022-07-29", "val": 4.0e11, "form": "10-K"}]}}
    assert m.latest_value(nvda) == ("2022-07-29", 4.0e11)


def test_original_preferred_over_amendment():
    m = load("01_select_sample.py")
    facts = {"units": {"USD": [{"end": "2022-06-30", "val": 5e9, "form": "10-K/A"},
                               {"end": "2022-06-30", "val": 4e9, "form": "10-K"}]}}
    assert m.latest_value(facts)[1] == 4e9


def test_sanity_filter_on_real_cases():
    m = load("01_select_sample.py")
    assert m.sanity_reason(40_584.8e9, 0.1e9).startswith("float above")   # NRXP
    assert m.sanity_reason(13_537.2e9, 1.6e9) != ""                        # Domino's
    assert "x total assets" in m.sanity_reason(2_404.6e9, 1.5e9)           # AbCellera
    assert "x total assets" in m.sanity_reason(532.0e9, 0.5e9)             # Forrester
    assert m.sanity_reason(2_830.1e9, 351e9) == ""                          # Apple
    assert m.sanity_reason(580.5e9, 82e9) == ""                             # Tesla
    assert m.sanity_reason(1e9, None) != ""                                 # cannot be checked


def test_later_nasdaq_movers_listed():
    sys.path.insert(0, str(HERE.parents[1]))
    from common.config import NOT_NASDAQ_AT_SIZE_DATE
    assert {"WMT", "LIN"} <= set(NOT_NASDAQ_AT_SIZE_DATE)
