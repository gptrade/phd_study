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
