"""Tests for the MD&A extractor on small synthetic filings.

    python -m pytest 03_text_processing/code
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mdna import extract_mdna, html_to_text, main_document, process_submission  # noqa: E402

BODY = " ".join(["Revenue increased because demand for our products grew in all segments."] * 80)


def submission(html: str, doc_type: str = "10-K") -> str:
    exhibit = "<DOCUMENT>\n<TYPE>EX-21\n<TEXT>Subsidiaries list</TEXT>\n</DOCUMENT>"
    return (f"<SEC-DOCUMENT>\n<DOCUMENT>\n<TYPE>{doc_type}\n<SEQUENCE>1\n<TEXT>\n{html}\n</TEXT>\n"
            f"</DOCUMENT>\n{exhibit}\n</SEC-DOCUMENT>")


TOC_AND_BODY = f"""<html><body>
<p>TABLE OF CONTENTS</p>
<p>Item 7. Management's Discussion and Analysis of Financial Condition 35</p>
<p>Item 7A. Quantitative and Qualitative Disclosures About Market Risk 50</p>
<p>Item 8. Financial Statements and Supplementary Data 52</p>
<p>PART II</p>
<p>ITEM&#160;7.&#160;MANAGEMENT&#8217;S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS</p>
<p>{BODY}</p>
<table><tr><td>Revenue</td><td>1,234,567</td><td>2,345,678</td><td>3,456,789</td></tr></table>
<p>ITEM 7A. QUANTITATIVE AND QUALITATIVE DISCLOSURES ABOUT MARKET RISK</p>
<p>Interest rate risk text.</p>
<p>Item 8. Financial Statements and Supplementary Data</p>
</body></html>"""


def test_main_document_picks_10k_not_exhibit():
    doc = main_document(submission("<p>hello</p>"))
    assert "hello" in doc and "Subsidiaries" not in doc


def test_no_10k_document():
    assert process_submission(submission("<p>x</p>", doc_type="8-K"))["status"] == "no_10k_doc"


def test_skips_table_of_contents_and_numeric_tables():
    res = process_submission(submission(TOC_AND_BODY))
    assert res["status"] == "ok"
    assert res["n_words_mdna"] > 500
    assert "1,234,567" not in res["mdna_text"]        # numeric table removed
    assert "Interest rate risk" not in res["mdna_text"]  # stops at Item 7A


def test_item7a_not_taken_as_start():
    text = "Item 7A. Quantitative and Qualitative Disclosures about Market Risk " + BODY
    assert extract_mdna(text)[1] == "no_item7"


def test_incorporated_by_reference():
    html = ("<p>Item 7. Management's Discussion and Analysis</p>"
            "<p>The information required by this item is incorporated herein by reference "
            "to the Annual Report to Shareholders, Exhibit 13.</p>"
            "<p>Item 8. Financial Statements</p>")
    assert extract_mdna(html_to_text(html))[1] == "by_reference"


def test_plain_text_filing():
    plain = ("ITEM 7. MANAGEMENT'S DISCUSSION AND ANALYSIS\n" + BODY +
             "\nITEM 8. FINANCIAL STATEMENTS AND SUPPLEMENTARY DATA\n")
    assert process_submission(submission(plain))["status"] == "ok"
