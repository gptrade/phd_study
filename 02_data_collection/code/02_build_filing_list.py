"""Step 2: list the documents to analyse for each sample firm.

    python 02_data_collection/code/02_build_filing_list.py

Kept (originals only, amendments excluded):
  10-K   annual reports with period end in [PERIOD_START, PERIOD_END]
  10-Q   quarterly reports with period end in [PERIOD_START, PERIOD_END]
  ER     the earnings release for each of those periods

Matching earnings releases to periods: an 8-K with Item 2.02 is not always
the earnings release. Tesla also files its quarterly production and delivery
numbers under Item 2.02, and some firms file preliminary results. For each
10-K/10-Q we keep the LAST Item 2.02 8-K filed after the period end and no
later than ER_LAG_DAYS after the 10-K/10-Q itself; the results release comes
just before (or with) the periodic report, the other announcements earlier.

Every row gets `period_end`, the fiscal period it belongs to (the key of the
firm-quarter panel).

Outputs: data/interim/filings.csv and data/interim/er_unmatched.csv
(Item 2.02 8-Ks not used, kept for checking).
"""
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from common.config import INTERIM, PERIOD_END, PERIOD_START  # noqa: E402
from edgar import submissions  # noqa: E402

ER_LAG_DAYS = 3  # a release may be filed up to 3 days after the 10-Q/10-K


def select(s: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (documents, unmatched Item 2.02 8-Ks) for one firm."""
    periodic = s[s.form.isin(["10-K", "10-Q"])
                 & s.reportDate.between(PERIOD_START, PERIOD_END)].copy()
    periodic["doc_type"] = periodic.form
    periodic["period_end"] = periodic.reportDate

    cand = s[(s.form == "8-K") & s["items"].fillna("").str.contains(r"\b2\.02\b")].copy()
    cand["fd"] = pd.to_datetime(cand.filingDate)
    used, releases = set(), []
    for p in periodic.itertuples():
        start = pd.Timestamp(p.reportDate)
        end = pd.Timestamp(p.filingDate) + pd.Timedelta(days=ER_LAG_DAYS)
        hits = cand[(cand.fd > start) & (cand.fd <= end) & ~cand.accessionNumber.isin(used)]
        if len(hits):
            er = hits.sort_values("fd").iloc[-1].copy()
            used.add(er.accessionNumber)
            er["doc_type"] = "ER"
            er["period_end"] = p.reportDate
            releases.append(er)
    ers = pd.DataFrame(releases).drop(columns="fd") if releases else periodic.iloc[0:0]
    unmatched = cand[~cand.accessionNumber.isin(used)
                     & cand.filingDate.between(PERIOD_START, "2026-12-31")].drop(columns="fd")
    return pd.concat([periodic, ers], ignore_index=True), unmatched


def main():
    firms = pd.read_csv(INTERIM / "sample_firms.csv")
    parts, extra = [], []
    for f in firms.itertuples():
        sel, unmatched = select(submissions(f.cik))
        sel["ticker"] = f.ticker
        unmatched["ticker"] = f.ticker
        parts.append(sel)
        extra.append(unmatched)
        c = sel.doc_type.value_counts().to_dict()
        n_periods = c.get("10-K", 0) + c.get("10-Q", 0)
        flag = "" if c.get("ER", 0) == n_periods else f"   <- {n_periods - c.get('ER', 0)} period(s) without a release"
        print(f"{f.ticker:6s} 10-K {c.get('10-K', 0):2d}  10-Q {c.get('10-Q', 0):2d}  "
              f"ER {c.get('ER', 0):2d}  (other 2.02 8-Ks: {len(unmatched)}){flag}")
    ren = {"accessionNumber": "accession", "filingDate": "filing_date",
           "reportDate": "report_date", "primaryDocument": "primary_document"}
    cols = ["cik", "ticker", "company", "doc_type", "form", "period_end", "accession",
            "filing_date", "report_date", "items", "primary_document"]
    df = pd.concat(parts, ignore_index=True).rename(columns=ren)[cols]
    df = df.sort_values(["ticker", "period_end", "doc_type"])
    df.to_csv(INTERIM / "filings.csv", index=False)
    pd.concat(extra, ignore_index=True).rename(columns=ren).to_csv(
        INTERIM / "er_unmatched.csv", index=False)
    print(f"\n{len(df)} documents for {df.cik.nunique()} firms -> {INTERIM / 'filings.csv'}")
    print(df.doc_type.value_counts().to_string())


if __name__ == "__main__":
    main()
