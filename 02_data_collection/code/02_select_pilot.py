"""Step 2: pick a random pilot sample of firms that filed a 10-K in every year.

    python 02_data_collection/code/02_select_pilot.py --n 50

Filing years 2022-2025 cover fiscal years ~2021-2024, i.e. two years before
and two after ChatGPT (FY2022 10-Ks are filed in early 2023).

Output: data/interim/pilot_filings.csv
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common.config import INTERIM, SEED  # noqa: E402


def main(n, years):
    df = pd.read_csv(INTERIM / "edgar_10k_index.csv")
    df["filing_year"] = df.date_filed.str[:4].astype(int)
    df = df[df.filing_year.isin(years)]
    # one 10-K per firm per year (keep the first; a second is usually a 10-KT)
    df = df.sort_values("date_filed").drop_duplicates(["cik", "filing_year"])
    full = df.groupby("cik").filing_year.nunique()
    eligible = full[full == len(years)].index
    pilot = pd.Series(eligible).sample(n=min(n, len(eligible)), random_state=SEED)
    out_df = df[df.cik.isin(pilot)].sort_values(["cik", "date_filed"])
    out = INTERIM / "pilot_filings.csv"
    out_df.to_csv(out, index=False)
    print(f"{len(eligible):,} firms filed every year; sampled {pilot.size} firms, {len(out_df)} filings -> {out}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=50)
    p.add_argument("--years", type=int, nargs="+", default=[2022, 2023, 2024, 2025])
    a = p.parse_args()
    main(a.n, a.years)
