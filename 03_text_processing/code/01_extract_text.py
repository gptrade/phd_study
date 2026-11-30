"""Step 4: extract MD&A (10-K, 10-Q) and press-release text (ER) for every
downloaded document, and write a quality report.

    python 03_text_processing/code/01_extract_text.py

Outputs:
  data/processed/text_docs.parquet                  one row per document, with text
  03_text_processing/output/text_quality.csv        status counts by document type and year
  03_text_processing/output/text_check_sample.csv   15 random documents to check by hand
"""
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from common.config import INTERIM, PROCESSED, RAW, SEED  # noqa: E402
from mdna import process_document  # noqa: E402

OUT = HERE.parent / "output"
DOCS = RAW / "edgar" / "docs"


def main():
    filings = pd.read_csv(INTERIM / "filings.csv")
    rows = []
    for r in filings.itertuples():
        ext = "txt" if r.doc_type == "ER" else "htm"
        f = DOCS / str(r.cik) / f"{r.accession}_{r.doc_type}.{ext}"
        if f.exists():
            res = process_document(f.read_text(encoding="utf-8", errors="ignore"), r.doc_type)
        else:
            res = {"status": "not_downloaded", "method": "", "n_words_doc": 0, "n_words_section": 0, "text": ""}
        rows.append({"cik": r.cik, "ticker": r.ticker, "doc_type": r.doc_type, "period_end": r.period_end,
                     "accession": r.accession, "filing_date": r.filing_date,
                     "report_date": r.report_date, **res})
    df = pd.DataFrame(rows)
    df["year"] = df.filing_date.str[:4].astype(int)
    df.to_parquet(PROCESSED / "text_docs.parquet", index=False)

    OUT.mkdir(exist_ok=True)
    q = df.pivot_table(index=["doc_type", "year"], columns="status", values="accession",
                       aggfunc="count", fill_value=0)
    q["ok_share"] = (q.get("ok", 0) / q.sum(axis=1)).round(3)
    q["median_words"] = df[df.status == "ok"].groupby(["doc_type", "year"]).n_words_section.median()
    q.to_csv(OUT / "text_quality.csv")
    df.sample(min(15, len(df)), random_state=SEED)[
        ["ticker", "doc_type", "accession", "status", "n_words_section"]].to_csv(
        OUT / "text_check_sample.csv", index=False)
    print(q.to_string())
    for t, g in df.groupby("doc_type"):
        print(f"{t}: ok share {(g.status == 'ok').mean():.1%}")
    print("Target: >= 95% for each document type")
    print("Next: python 03_text_processing/code/02_check_sections.py")


if __name__ == "__main__":
    main()
