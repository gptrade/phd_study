"""Pre-ChatGPT AI-talent exposure of the sample firms, from Babina, Fedyk, He &
Hodson (2024, JFE) data (Cognism resumes; real values per their dataset_list).

    python 02_data_collection/code/05_babina_exposure.py

Inputs:  data/raw/babina2024/data/ai_firm_map_2021.dta  (gvkey, year 2005-2021,
         aiempl, totalempl) and 02_data_collection/output/sample_gvkey.csv
         (ticker -> gvkey; written by hand, to be confirmed with the WRDS
         CRSP/Compustat link once available).
Output:  data/processed/ai_exposure.csv (local only: derived from their data)

Per firm: AI share of employees (aiempl / totalempl) averaged over 2019-2021
(the exposure used in the DiD), the 2010 share, and the change. The printed
employee counts are a plausibility check of each gvkey: a wrong gvkey shows
up as a firm with far too few employees or no data. Resume coverage is
partial, so counts are below reported headcount, but the ranking should be
sensible (e.g. Amazon and Apple large, Adobe and Intuit small).
"""
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from common.config import PROCESSED, RAW  # noqa: E402

BABINA = RAW / "babina2024" / "data" / "ai_firm_map_2021.dta"
LINK = HERE.parent / "output" / "sample_gvkey.csv"
PRE = (2019, 2021)


def exposure(panel: pd.DataFrame, link: pd.DataFrame) -> pd.DataFrame:
    df = panel.merge(link[["ticker", "gvkey"]], on="gvkey", how="inner")
    df["ai_share"] = df.aiempl / df.totalempl.where(df.totalempl > 0)
    pre = df[df.year.between(*PRE)].groupby("ticker").agg(
        ai_share_2019_21=("ai_share", "mean"), aiempl_2021=("aiempl", "last"),
        totalempl_2021=("totalempl", "last"))
    base = df[df.year == 2010].set_index("ticker").ai_share.rename("ai_share_2010")
    out = link.set_index("ticker")[["gvkey", "confidence"]].join(pre).join(base)
    out["change_2010_21"] = out.ai_share_2019_21 - out.ai_share_2010
    out["years_found"] = df.groupby("ticker").year.agg(lambda y: f"{y.min()}-{y.max()}")
    return out.sort_values("ai_share_2019_21", ascending=False)


def main():
    if not BABINA.exists():
        sys.exit(f"Not found: {BABINA}")
    panel = pd.read_stata(BABINA)
    panel["gvkey"] = panel.gvkey.astype(int)
    link = pd.read_csv(LINK)
    out = exposure(panel, link)
    out.to_csv(PROCESSED / "ai_exposure.csv")
    show = out.assign(ai_share_2019_21=lambda d: (100 * d.ai_share_2019_21).round(2),
                      ai_share_2010=lambda d: (100 * d.ai_share_2010).round(2),
                      change_2010_21=lambda d: (100 * d.change_2010_21).round(2))
    print("AI share of employees, % (Babina et al. data, Cognism resumes)\n")
    print(show[["gvkey", "confidence", "years_found", "totalempl_2021", "aiempl_2021",
                "ai_share_2010", "ai_share_2019_21", "change_2010_21"]].to_string())
    missing = out[out.totalempl_2021.isna()].index.tolist()
    if missing:
        print(f"\nNo data for: {missing} -> check these gvkeys")
    print(f"\nSaved to {PROCESSED / 'ai_exposure.csv'}")


if __name__ == "__main__":
    main()
