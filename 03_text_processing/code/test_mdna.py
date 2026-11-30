"""Tests for the text extractor on small synthetic documents.

    python -m pytest 03_text_processing/code 02_data_collection/code
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mdna import extract_section, html_to_text, main_document, process_document  # noqa: E402

BODY = " ".join(["Revenue increased because demand for our products grew in all segments."] * 80)

TENK = f"""<html><body>
<p>TABLE OF CONTENTS</p>
<p>Item 7. Management's Discussion and Analysis of Financial Condition 35</p>
<p>Item 7A. Quantitative and Qualitative Disclosures About Market Risk 50</p>
<p>Item 8. Financial Statements and Supplementary Data 52</p>
<p>ITEM&#160;7.&#160;MANAGEMENT&#8217;S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS</p>
<p>{BODY}</p>
<table><tr><td>Revenue</td><td>1,234,567</td><td>2,345,678</td><td>3,456,789</td></tr></table>
<p>ITEM 7A. QUANTITATIVE AND QUALITATIVE DISCLOSURES ABOUT MARKET RISK</p>
<p>Interest rate risk text.</p>
<p>Item 8. Financial Statements and Supplementary Data</p>
</body></html>"""

TENQ = f"""<html><body>
<p>PART I. FINANCIAL INFORMATION</p>
<p>Item 1. Financial Statements</p><p>Balance sheet text.</p>
<p>Item 2. Management's Discussion and Analysis of Financial Condition and Results of Operations</p>
<p>{BODY}</p>
<p>Item 3. Quantitative and Qualitative Disclosures About Market Risk</p>
<p>Market risk text.</p>
<p>Item 4. Controls and Procedures</p>
<p>PART II. OTHER INFORMATION</p>
<p>Item 2. Unregistered Sales of Equity Securities and Use of Proceeds</p>
</body></html>"""

ER = f"""<html><body><p>Company Reports Third Quarter Results</p><p>{BODY}</p>
<table><tr><td>Net sales</td><td>94,930</td><td>89,498</td></tr></table></body></html>"""


def test_10k_skips_toc_and_numeric_tables():
    res = process_document(TENK, "10-K")
    assert res["status"] == "ok" and res["n_words_section"] > 500
    assert "1,234,567" not in res["text"]
    assert "Interest rate risk" not in res["text"]


def test_10q_mdna_stops_at_item3():
    res = process_document(TENQ, "10-Q")
    assert res["status"] == "ok"
    assert "Market risk text" not in res["text"] and "Balance sheet text" not in res["text"]


def test_10q_part2_item2_not_taken():
    html = "<p>Item 2. Unregistered Sales of Equity Securities</p><p>" + BODY + "</p>"
    assert process_document(html, "10-Q")["status"] == "not_found"


def test_earnings_release_whole_text_without_tables():
    res = process_document(ER, "ER")
    assert res["status"] == "ok" and "94,930" not in res["text"]


def test_item7a_not_taken_as_start():
    text = "Item 7A. Quantitative and Qualitative Disclosures about Market Risk " + BODY
    assert extract_section(text, "10-K")[1] == "not_found"


def test_incorporated_by_reference():
    html = ("<p>Item 7. Management's Discussion and Analysis</p>"
            "<p>The information required by this item is incorporated herein by reference "
            "to the Annual Report to Shareholders, Exhibit 13.</p>"
            "<p>Item 8. Financial Statements</p>")
    assert extract_section(html_to_text(html), "10-K")[1] == "by_reference"


def test_plain_text_document():
    plain = ("ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS\n" + BODY +
             "\nITEM 8. FINANCIAL STATEMENTS AND SUPPLEMENTARY DATA\n")
    assert process_document(plain, "10-K")["status"] == "ok"


def test_main_document_from_full_submission():
    sub = ("<DOCUMENT>\n<TYPE>10-K\n<TEXT>\nhello\n</TEXT>\n</DOCUMENT>"
           "<DOCUMENT>\n<TYPE>EX-21\n<TEXT>subs</TEXT>\n</DOCUMENT>")
    assert "hello" in main_document(sub)


# Layouts seen in real 10-Ks (Apple, Microsoft, Coca-Cola, J&J, Meta, 2024-25)
PROSE = " ".join(["Net sales grew as demand for services and products increased across all regions."] * 70)
RISK = " ".join(["Our business is subject to many risks that could harm results."] * 300)

REAL_LAYOUT = f"""<html><body>
<table><tr><td>Item 1A.</td><td>Risk Factors</td><td>5</td></tr>
<tr><td>Item 7.</td><td>Management’s Discussion and Analysis of Financial Condition and Results of Operations</td><td>21</td></tr>
<tr><td>Item 7A.</td><td>Quantitative and Qualitative Disclosures About Market Risk</td><td>27</td></tr>
<tr><td>Item 8.</td><td>Financial Statements and Supplementary Data</td><td>28</td></tr></table>
<div><span>Item 1A.</span><span> Risk Factors</span></div>
<p>{RISK} For segment data see Part II, Item 7, Management’s Discussion and Analysis of Financial Condition of this report.</p>
<p>See “Item 7. Management’s Discussion and Analysis of Financial Condition” for more.</p>
<div><span style="font-weight:bold">Item 7.</span><span style="font-weight:bold">Management’s Discussion and Analysis of Financial Condition and Results of Operations</span></div>
<p>{PROSE}</p>
<p>The notes are included in Part II, Item 8, Financial Statements and Supplementary Data of this report.</p>
<div><span>Item 7A.</span><span> Quantitative and Qualitative Disclosures About Market Risk</span></div>
<p>Market risk text.</p>
<div><span>Item 8.</span><span> Financial Statements and Supplementary Data</span></div>
</body></html>"""


def test_real_layout_starts_at_heading_not_toc_or_cross_reference():
    res = process_document(REAL_LAYOUT, "10-K")
    assert res["status"] == "ok"
    assert res["text"].startswith("Item 7.")
    assert "risks that could harm" not in res["text"]   # risk factors excluded
    assert "Market risk text" not in res["text"]        # stops at Item 7A
    assert "Part II, Item 8" in res["text"]             # cross-reference to Item 8 does not cut it short
    assert 900 < res["n_words_section"] < 1100


def test_toc_only_document_is_not_ok():
    toc_only = REAL_LAYOUT.split("<div><span>Item 1A.")[0] + "</body></html>"
    assert process_document(toc_only, "10-K")["status"] != "ok"


def test_too_long_flag():
    html = "<p>Item 7. Management’s Discussion and Analysis</p><p>" + " ".join(["word"] * 31_000) + "</p>"
    assert process_document(html, "10-K")["status"] == "too_long"


def test_release_picked_by_sec_type_not_file_name():
    """Amgen-style 8-K: restated tables in EX-99.2, press release in EX-99.1."""
    sub = ("<SEC-DOCUMENT>\n<DOCUMENT>\n<TYPE>8-K\n<SEQUENCE>1\n<TEXT><p>Item 2.02 Results</p></TEXT>\n</DOCUMENT>\n"
           "<DOCUMENT>\n<TYPE>EX-99.2\n<SEQUENCE>3\n<FILENAME>amgn-ex992_2022331xq1.htm\n"
           "<TEXT><p>Recast of 2021 quarterly data</p></TEXT>\n</DOCUMENT>\n"
           "<DOCUMENT>\n<TYPE>EX-99.1\n<SEQUENCE>2\n<FILENAME>q1fy22pr.htm\n"
           f"<TEXT>{ER}</TEXT>\n</DOCUMENT>\n</SEC-DOCUMENT>")
    res = process_document(sub, "ER")
    assert res["status"] == "ok" and "Third Quarter Results" in res["text"]
    assert "Recast" not in res["text"]


def test_release_8k_without_exhibit():
    sub = "<DOCUMENT>\n<TYPE>8-K\n<TEXT><p>Item 2.02</p></TEXT>\n</DOCUMENT>"
    assert process_document(sub, "ER")["status"] == "no_ex99"
