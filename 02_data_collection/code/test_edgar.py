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
        "accessionNumber": [f"a{i}" for i in range(6)],
        "form": ["10-K", "10-K", "10-Q", "10-Q", "10-K/A", "8-K"],
        "reportDate": ["2018-12-31", "2019-12-31", "2026-09-30", "2026-12-31", "2020-12-31", "2026-12-15"],
        "filingDate": ["2019-02-01", "2020-02-01", "2026-10-30", "2027-02-01", "2021-03-01", "2026-12-15"],
        "items": ["", "", "", "", "", "5.02"],
    })
    docs, _ = m.select(s)
    assert list(docs.doc_type) == ["10-K", "10-Q"]


def test_tesla_style_releases_matched_to_quarters():
    """Two Item 2.02 8-Ks per quarter (deliveries, then results): keep the results."""
    m = load("02_build_filing_list.py")
    s = pd.DataFrame({
        "accessionNumber": ["k23", "q1", "deliv_q4", "results_q4", "deliv_q1", "results_q1", "prelim"],
        "form": ["10-K", "10-Q", "8-K", "8-K", "8-K", "8-K", "8-K"],
        "reportDate": ["2023-12-31", "2024-03-31", "", "", "", "", ""],
        "filingDate": ["2024-01-29", "2024-04-24", "2024-01-02", "2024-01-24", "2024-04-02", "2024-04-23", "2023-06-01"],
        "items": ["", "", "2.02,7.01", "2.02,9.01", "2.02", "2.02,9.01", "2.02"],
    })
    docs, unmatched = m.select(s)
    er = docs[docs.doc_type == "ER"].set_index("period_end").accessionNumber.to_dict()
    assert er == {"2023-12-31": "results_q4", "2024-03-31": "results_q1"}
    assert set(unmatched.accessionNumber) == {"deliv_q4", "deliv_q1", "prelim"}


def test_release_filed_after_10q_same_week():
    """Some firms file the 10-Q a day before the release 8-K."""
    m = load("02_build_filing_list.py")
    s = pd.DataFrame({
        "accessionNumber": ["q", "er"], "form": ["10-Q", "8-K"],
        "reportDate": ["2025-06-30", ""], "filingDate": ["2025-07-30", "2025-07-31"],
        "items": ["", "2.02"],
    })
    docs, _ = m.select(s)
    assert docs[docs.doc_type == "ER"].period_end.tolist() == ["2025-06-30"]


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


def test_exhibit_from_index_page_uses_type_column():
    m = load("03_download_filings.py")
    html = """<table class="tableFile" summary="Document Format Files">
    <tr><th>Seq</th><th>Description</th><th>Document</th><th>Type</th><th>Size</th></tr>
    <tr><td>1</td><td>8-K</td><td><a href="/ix?doc=/Archives/edgar/data/1045810/000104581024000029/nvda-20240221.htm">nvda-20240221.htm</a></td><td>8-K</td><td>30k</td></tr>
    <tr><td>2</td><td>PRESS RELEASE</td><td><a href="/Archives/edgar/data/1045810/000104581024000029/q4fy24pr.htm">q4fy24pr.htm</a></td><td>EX-99.1</td><td>300k</td></tr>
    <tr><td>3</td><td>CFO COMMENTARY</td><td><a href="/Archives/edgar/data/1045810/000104581024000029/q4fy24cfocommentary.htm">q4fy24cfocommentary.htm</a></td><td>EX-99.2</td><td>90k</td></tr>
    </table>"""
    assert m.exhibit_from_index_page(html) == "q4fy24pr.htm"
    only_99 = html.replace("EX-99.1", "EX-99")
    assert m.exhibit_from_index_page(only_99) == "q4fy24pr.htm"
    assert m.exhibit_from_index_page("<html></html>") is None
