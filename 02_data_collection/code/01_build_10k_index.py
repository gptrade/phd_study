"""Step 1: list every 10-K filed in the chosen years from the EDGAR full index.

    python 02_data_collection/code/01_build_10k_index.py --years 2022 2023 2024 2025

Output: data/interim/edgar_10k_index.csv
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common.config import INTERIM, RAW  # noqa: E402
from edgar import BASE, get, parse_form_index  # noqa: E402

FORMS = {"10-K", "10-K405", "10-KT"}  # original annual reports; amendments (10-K/A) excluded


def main(years):
    cache = RAW / "edgar" / "full-index"
    cache.mkdir(parents=True, exist_ok=True)
    rows = []
    for year in years:
        for q in (1, 2, 3, 4):
            f = cache / f"{year}_QTR{q}_form.idx"
            if not f.exists():
                try:
                    f.write_bytes(get(f"{BASE}edgar/full-index/{year}/QTR{q}/form.idx"))
                except Exception as e:  # future quarters do not exist yet
                    print(f"skip {year} Q{q}: {e}")
                    continue
            got = [r for r in parse_form_index(f.read_text(encoding="latin-1")) if r["form"] in FORMS]
            print(f"{year} Q{q}: {len(got):,} 10-K filings")
            rows += got
    df = pd.DataFrame(rows).drop_duplicates("accession")
    out = INTERIM / "edgar_10k_index.csv"
    df.to_csv(out, index=False)
    print(f"Saved {len(df):,} filings from {df.cik.nunique():,} firms to {out}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--years", type=int, nargs="+", default=[2022, 2023, 2024, 2025])
    main(p.parse_args().years)
