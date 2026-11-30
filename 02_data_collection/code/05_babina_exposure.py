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
PRE_LAST, PRE_FIRST, PRE_YEARS = 2021, 2016, 3   # latest 3 years available in 2016-2021
CRSP_TIC = RAW / "babina2024" / "data" / "crsp_return.dta"


def exposure(panel: pd.DataFrame, link: pd.DataFrame) -> pd.DataFrame:
    """Exposure = mean AI share over each firm's latest PRE_YEARS years with data
    in PRE_FIRST..PRE_LAST (most firms 2019-2021; some files end earlier)."""
    df = panel.merge(link[["ticker", "gvkey"]], on="gvkey", how="inner")
    df["ai_share"] = df.aiempl / df.totalempl.where(df.totalempl > 0)
    win = df[df.year.between(PRE_FIRST, PRE_LAST) & df.ai_share.notna()]
    win = win.sort_values("year").groupby("ticker").tail(PRE_YEARS)
    pre = win.groupby("ticker").agg(
        ai_share_pre=("ai_share", "mean"), years_used=("year", lambda y: f"{y.min()}-{y.max()}"),
        aiempl_last=("aiempl", "last"), totalempl_last=("totalempl", "last"))
    base = df[df.year == 2010].set_index("ticker").ai_share.rename("ai_share_2010")
    out = link.set_index("ticker")[["gvkey", "confidence"]].join(pre).join(base)
    out["change_2010_pre"] = out.ai_share_pre - out.ai_share_2010
    out["years_in_file"] = df.groupby("ticker").year.agg(lambda y: f"{y.min()}-{y.max()}")
    return out.sort_values("ai_share_pre", ascending=False)


def crosscheck_gvkeys(link: pd.DataFrame) -> pd.DataFrame:
    """Compare our hand-written gvkeys with the ticker-gvkey pairs in the
    package's crsp_return.dta (identifiers only; its returns are pseudo data)."""
    if not CRSP_TIC.exists():
        return pd.DataFrame()
    c = pd.read_stata(CRSP_TIC, columns=["tic", "gvkey"]).dropna()
    c["tic"] = c.tic.astype(str).str.upper().str.strip()
    c["gvkey"] = c.gvkey.astype(int)
    pairs = c.groupby("tic").gvkey.agg(lambda g: sorted(set(g)))
    out = link[["ticker", "gvkey"]].copy()
    out["package_gvkey"] = out.ticker.map(pairs)
    out["check"] = [("not in file" if not isinstance(p, list) else
                     "same" if g in p else "DIFFERENT") for g, p in zip(out.gvkey, out.package_gvkey)]
    return out


def main():
    if not BABINA.exists():
        sys.exit(f"Not found: {BABINA}")
    panel = pd.read_stata(BABINA)
    panel["gvkey"] = panel.gvkey.astype(int)
    link = pd.read_csv(LINK)
    out = exposure(panel, link)
    out.to_csv(PROCESSED / "ai_exposure.csv")
    show = out.assign(**{c: (100 * out[c]).round(2) for c in ["ai_share_2010", "ai_share_pre", "change_2010_pre"]})
    print("AI share of employees, % (Babina et al. data, Cognism resumes)\n")
    print(show[["gvkey", "confidence", "years_in_file", "years_used", "totalempl_last", "aiempl_last",
                "ai_share_2010", "ai_share_pre", "change_2010_pre"]].to_string())
    check = crosscheck_gvkeys(link)
    if len(check):
        print("\nOur gvkeys vs ticker-gvkey pairs in the package (crsp_return.dta):")
        print(check.to_string(index=False))
    missing = out[out.totalempl_last.isna()].index.tolist()
    if missing:
        print(f"\nNo data for: {missing} -> check these gvkeys")
    print(f"\nSaved to {PROCESSED / 'ai_exposure.csv'}")


if __name__ == "__main__":
    main()
