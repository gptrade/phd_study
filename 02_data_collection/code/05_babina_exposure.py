"""Pre-ChatGPT AI-talent exposure of the sample firms, from Babina, Fedyk, He &
Hodson (2024, JFE) data (Cognism resumes; real values per their dataset_list).

    python 02_data_collection/code/05_babina_exposure.py

Inputs:  data/raw/babina2024/data/ai_firm_map_2021.dta (2005-2021), falling
         back to ai_firm_map_aitech.dta (to 2020) and ai_firm_map.dta (to 2018)
         for firms absent from it (gvkey, year, aiempl, totalempl), and 02_data_collection/output/sample_gvkey.csv
         (ticker -> gvkey; written by hand, to be confirmed with the WRDS
         CRSP/Compustat link once available).
Output:  data/processed/ai_exposure.csv (local only: derived from their data)

Per firm: AI share of employees (aiempl / totalempl) averaged over the latest 3 well-covered years up to 2021 (2019-2021 for most firms)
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

DATA = RAW / "babina2024" / "data"
SOURCES = ["ai_firm_map_2021.dta", "ai_firm_map_aitech.dta", "ai_firm_map.dta"]   # in order of preference
BABINA = DATA / SOURCES[0]
MIN_COVERAGE = 0.25   # drop firm-years whose counted employees fall below 25% of the firm's own peak
MIN_COUNTED = 5_000   # below this many counted employees the AI share is noise (1-3 AI workers): set missing
LOW_COVERAGE = {"COST": "about 3% of ~300,000 employees counted (warehouse staff rarely have online resumes)"}
LINK = HERE.parent / "output" / "sample_gvkey.csv"
PRE_LAST, PRE_FIRST, PRE_YEARS = 2021, 2010, 3   # latest 3 well-covered years in 2010-2021


def exposure(panel: pd.DataFrame, link: pd.DataFrame) -> pd.DataFrame:
    """Exposure = mean AI share over each firm's latest PRE_YEARS years with data
    in PRE_FIRST..PRE_LAST (most firms 2019-2021; some files end earlier)."""
    df = panel.merge(link[["ticker", "gvkey"]], on="gvkey", how="inner")
    peak = df[df.year >= 2010].groupby("ticker").totalempl.transform("max")
    df["covered"] = df.totalempl >= MIN_COVERAGE * peak.reindex(df.index).fillna(df.totalempl)
    df["ai_share"] = (df.aiempl / df.totalempl.where(df.totalempl > 0)).where(df.covered)
    win = df[df.year.between(PRE_FIRST, PRE_LAST) & df.ai_share.notna()]
    win = win.sort_values("year").groupby("ticker").tail(PRE_YEARS)
    pre = win.groupby("ticker").agg(
        ai_share_pre=("ai_share", "mean"), years_used=("year", lambda y: f"{y.min()}-{y.max()}"),
        aiempl_last=("aiempl", "last"), totalempl_last=("totalempl", "last"))
    base = df[df.year == 2010].set_index("ticker").ai_share.rename("ai_share_2010")
    out = link.set_index("ticker")[["gvkey", "confidence"]].join(pre).join(base)
    out["change_2010_pre"] = out.ai_share_pre - out.ai_share_2010
    out["reliable"] = out.totalempl_last >= MIN_COUNTED
    out["ai_share_raw"] = out.ai_share_pre
    out.loc[~out.reliable, ["ai_share_pre", "change_2010_pre"]] = float("nan")
    out["note"] = out.index.map(lambda t: LOW_COVERAGE.get(t, ""))
    out.loc[~out.reliable, "note"] = "fewer than 5,000 counted employees: exposure set missing"
    out["years_in_file"] = df.groupby("ticker").year.agg(lambda y: f"{y.min()}-{y.max()}")
    out["years_dropped_low_coverage"] = df[~df.covered & (df.year >= 2010)].groupby("ticker").year.agg(
        lambda y: ",".join(str(v) for v in sorted(y)))
    if "source" in df:
        out["source"] = df.groupby("ticker").source.first()
    return out.sort_values("ai_share_pre", ascending=False)


def load_panel() -> pd.DataFrame:
    """Firm-years from the preferred file; firms absent there are taken from
    the next file that has them."""
    parts, seen = [], set()
    for name in SOURCES:
        f = DATA / name
        if not f.exists():
            continue
        d = pd.read_stata(f, columns=["gvkey", "year", "aiempl", "totalempl"])
        d["gvkey"] = d.gvkey.astype(int)
        d = d[~d.gvkey.isin(seen)].assign(source=name.replace(".dta", ""))
        seen |= set(d.gvkey)
        parts.append(d)
    return pd.concat(parts, ignore_index=True)


def main():
    if not BABINA.exists():
        sys.exit(f"Not found: {BABINA}")
    panel = load_panel()
    link = pd.read_csv(LINK)
    out = exposure(panel, link)
    out.to_csv(PROCESSED / "ai_exposure.csv")
    show = out.assign(**{c: (100 * out[c]).round(2) for c in ["ai_share_2010", "ai_share_raw", "ai_share_pre", "change_2010_pre"]})
    print("AI share of employees, % (Babina et al. data, Cognism resumes)\n")
    print(show[["gvkey", "source", "years_used", "totalempl_last", "aiempl_last", "reliable",
                "ai_share_raw", "ai_share_pre", "change_2010_pre"]].to_string())
    notes = out[out.note != ""].note
    if len(notes):
        print("\nNotes:\n" + "\n".join(f"  {t}: {n}" for t, n in notes.items()))
    print(f"\nReliable exposure for {int(out.reliable.sum())} of {len(out)} firms (>= {MIN_COUNTED:,} counted employees).")
    print(f"\nYears with counted employees below {MIN_COVERAGE:.0%} of the firm's peak are dropped (resume coverage collapse).")
    missing = out[out.totalempl_last.isna()].index.tolist()
    if missing:
        print(f"\nNo data for: {missing} -> check these gvkeys")
    print(f"\nSaved to {PROCESSED / 'ai_exposure.csv'}")


if __name__ == "__main__":
    main()
