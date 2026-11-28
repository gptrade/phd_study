"""Step 2: list the documents to analyse for each sample firm.

    python 02_data_collection/code/02_build_filing_list.py

Kept (originals only, amendments excluded):
  10-K   annual reports with period end in [PERIOD_START, PERIOD_END]
  10-Q   quarterly reports with period end in [PERIOD_START, PERIOD_END]
  ER     earnings releases: 8-K with Item 2.02, filed in [ER_FILED_FROM, ER_FILED_TO]
         (the window that covers results for fiscal Q1 2019 to Q3 2026)

Output: data/interim/filings.csv
"""
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from common.config import ER_FILED_FROM, ER_FILED_TO, INTERIM, PERIOD_END, PERIOD_START  # noqa: E402
from edgar import submissions  # noqa: E402


def select(s: pd.DataFrame) -> pd.DataFrame:
    periodic = s.form.isin(["10-K", "10-Q"]) & s.reportDate.between(PERIOD_START, PERIOD_END)
    er = ((s.form == "8-K") & s["items"].fillna("").str.contains(r"\b2\.02\b")
          & s.filingDate.between(ER_FILED_FROM, ER_FILED_TO))
    out = s[periodic | er].copy()
    out["doc_type"] = out.form.where(out.form != "8-K", "ER")
    return out


def main():
    firms = pd.read_csv(INTERIM / "sample_firms.csv")
    parts = []
    for f in firms.itertuples():
        sel = select(submissions(f.cik))
        sel["ticker"] = f.ticker
        parts.append(sel)
        counts = sel.doc_type.value_counts().to_dict()
        print(f"{f.ticker:6s} 10-K {counts.get('10-K', 0):2d}  10-Q {counts.get('10-Q', 0):2d}  ER {counts.get('ER', 0):2d}")
    df = pd.concat(parts, ignore_index=True).rename(columns={
        "accessionNumber": "accession", "filingDate": "filing_date",
        "reportDate": "report_date", "primaryDocument": "primary_document"})
    df = df[["cik", "ticker", "company", "doc_type", "form", "accession", "filing_date",
             "report_date", "items", "primary_document"]].sort_values(["ticker", "filing_date"])
    df.to_csv(INTERIM / "filings.csv", index=False)
    print(f"\n{len(df)} documents for {df.cik.nunique()} firms -> {INTERIM / 'filings.csv'}")
    print(df.doc_type.value_counts().to_string())


if __name__ == "__main__":
    main()
