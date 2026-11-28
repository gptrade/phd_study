"""Step 4: extract MD&A from every downloaded 10-K and write a quality report.

    python 03_text_processing/code/01_extract_mdna.py --list data/interim/pilot_filings.csv

Outputs:
  data/processed/mdna_pilot.parquet               one row per filing, with text
  03_text_processing/output/mdna_quality.csv      status counts by filing year
  03_text_processing/output/mdna_check_sample.csv 10 random filings to check by hand
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from common.config import PROCESSED, RAW, SEED  # noqa: E402
from mdna import process_submission  # noqa: E402

OUT = HERE.parent / "output"


def main(list_path, name):
    filings = pd.read_csv(list_path)
    rows = []
    for r in filings.itertuples():
        f = RAW / "edgar" / "10k" / str(r.cik) / f"{r.accession}.txt"
        if not f.exists():
            res = {"status": "not_downloaded", "n_words_doc": 0, "n_words_mdna": 0, "mdna_text": ""}
        else:
            res = process_submission(f.read_text(encoding="utf-8", errors="ignore"))
        rows.append({"cik": r.cik, "company": r.company, "accession": r.accession,
                     "date_filed": r.date_filed, "filing_year": int(str(r.date_filed)[:4]), **res})
    df = pd.DataFrame(rows)
    df.to_parquet(PROCESSED / f"mdna_{name}.parquet", index=False)

    OUT.mkdir(exist_ok=True)
    q = df.pivot_table(index="filing_year", columns="status", values="accession",
                       aggfunc="count", fill_value=0)
    q["ok_share"] = (q.get("ok", 0) / q.sum(axis=1)).round(3)
    q["median_mdna_words"] = df[df.status == "ok"].groupby("filing_year").n_words_mdna.median()
    q.to_csv(OUT / "mdna_quality.csv")
    df.sample(min(10, len(df)), random_state=SEED)[
        ["cik", "company", "accession", "status", "n_words_mdna"]].to_csv(
        OUT / "mdna_check_sample.csv", index=False)
    print(q.to_string())
    print(f"\nOverall ok share: {(df.status == 'ok').mean():.1%}  (target >= 95%)")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--list", required=True)
    p.add_argument("--name", default="pilot")
    a = p.parse_args()
    main(a.list, a.name)
