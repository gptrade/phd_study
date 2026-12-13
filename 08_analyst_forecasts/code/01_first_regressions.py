"""First regressions: AI-written disclosure and analyst / market outcomes (RQ3).

    python 08_analyst_forecasts/code/01_first_regressions.py --vocab adj            # earnings releases
    python 08_analyst_forecasts/code/01_first_regressions.py --vocab adj --doc all  # every document type

Input: data/processed/panel_docs_<vocab>.parquet (02_data_collection/code/08_build_panel.py).

Two specifications for each outcome, both with firm and year-quarter fixed effects:

  A  association:  y = b * AI share (pp) + controls + firm FE + quarter FE
     Does a document with more AI-style text go with different outcomes?
     Not causal: firms choose how to write.

  B  difference-in-differences:  y = b * (post-ChatGPT x high AI exposure) + controls + FE
     Did outcomes change more after 30 Nov 2022 for firms whose workforce was
     more AI-skilled before ChatGPT (Babina et al. data, above-median share)?
     The main effects are absorbed by the fixed effects. Firms with reliable
     exposure only (17 of 20).

Outcomes (all in percent; analyst measures are for the next fiscal quarter):
  disp_post    dispersion of forecasts in the 30 days after, / price
  ferr_post    |consensus after - actual EPS| / price
  abs_rev      mean |revision| of analysts who revise, / price
  rev_share    share of analysts with a prior forecast who revise
  abs_car      |market-adjusted return|, days -1..+1
  abvol        log abnormal volume, days 0..+1
  vol_post     std of market-adjusted daily returns, days +2..+21

Controls: log assets, market-to-book, leverage, ROA, loss; analyst outcomes also
log(1 + analysts before); disp_post also dispersion before; vol_post also
volatility before. Outcomes and continuous controls winsorised at 1% / 99%.

Inference: standard errors clustered by firm, and, because 20 (or 17) clusters
are few, a wild cluster bootstrap p-value (Rademacher weights, null imposed,
999 draws; Cameron, Gelbach and Miller 2008). Read p_wild first.

Output (aggregate, committed): 08_analyst_forecasts/output/first_regressions_<vocab>_<doc>.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from common.config import CHATGPT_RELEASE, PROCESSED, SEED  # noqa: E402
from common.inference import cluster_t, wild_p  # noqa: E402,F401

OUT = HERE.parent / "output"
BASE = ["size", "mtb", "lev", "roa", "loss"]
OUTCOMES = {  # name: (column, scale to percent, extra controls)
    "disp_post": ("disp_post", 100, ["log_n_pre", "disp_pre"]),
    "ferr_post": ("ferr_post", 100, ["log_n_pre"]),
    "abs_rev": ("abs_rev", 100, ["log_n_pre"]),
    "rev_share": ("rev_share", 100, ["log_n_pre"]),
    "abs_car": ("abs_car_m1p1", 100, []),
    "abvol": ("abvol_0p1", 1, []),
    "vol_post": ("vol_post", 100, ["vol_pre"]),
}


def winsor(s: pd.Series, p=0.01) -> pd.Series:
    lo, hi = s.quantile([p, 1 - p])
    return s.clip(lo, hi)


def prepare(panel: pd.DataFrame, doc: str) -> pd.DataFrame:
    d = panel if doc == "all" else panel[panel.doc_type == doc]
    d = d.copy()
    d["ai_pp"] = 100 * d["alpha"]
    d["filing_date"] = pd.to_datetime(d.filing_date)
    d["post"] = (d.filing_date >= CHATGPT_RELEASE).astype(float)
    d["yq"] = d.filing_date.dt.to_period("Q").astype(str)
    d["post_x_high"] = d.post * d.high_ai_exposure
    d["log_n_pre"] = np.log1p(d.n_analysts_pre)
    d["disp_pre"] = 100 * d.disp_pre
    d["vol_pre"] = 100 * d.vol_pre
    for name, (col, scale, _) in OUTCOMES.items():
        d[name] = scale * d[col]
    for c in list(OUTCOMES) + BASE[:4] + ["disp_pre", "vol_pre", "ai_pp"]:
        d[c] = winsor(d[c].astype(float))
    return d


def run(d: pd.DataFrame, outcome: str, key: str, controls: list[str], fe: str, draws: int) -> dict:
    cols = [outcome, key, "ticker", "yq"] + controls + (["doc_type"] if "doc_type" in fe else [])
    s = d[cols].dropna()
    if len(s) < 50 or s[key].std() == 0:
        return {}
    controls = [c for c in controls if s[c].nunique() > 1]   # e.g. no losses in the sample
    rhs = " + ".join([key] + controls) + fe
    m = smf.ols(f"{outcome} ~ {rhs}", data=s).fit(cov_type="cluster",
                                                 cov_kwds={"groups": pd.factorize(s.ticker)[0]})
    X, y = m.model.exog, m.model.endog
    j = m.model.exog_names.index(key)
    cl = pd.factorize(s.ticker)[0]
    return {"coef": m.params[key], "se_cluster": m.bse[key], "p_cluster": m.pvalues[key],
            "p_wild": wild_p(X, y, cl, j, draws), "n": len(s), "firms": s.ticker.nunique(),
            "mean_y": s[outcome].mean(), "sd_key": s[key].std()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vocab", default="adj")
    ap.add_argument("--doc", default="ER", choices=["ER", "10-Q", "10-K", "all"])
    ap.add_argument("--draws", type=int, default=999)
    args = ap.parse_args()

    d = prepare(pd.read_parquet(PROCESSED / f"panel_docs_{args.vocab}.parquet"), args.doc)
    fe = " + C(ticker) + C(yq)" + (" + C(doc_type)" if args.doc == "all" else "")
    rows = []
    for name, (_, _, extra) in OUTCOMES.items():
        ctrl = BASE + extra
        for spec, key in (("A: AI share (pp)", "ai_pp"), ("B: post x high exposure", "post_x_high")):
            r = run(d, name, key, ctrl, fe, args.draws)
            if r:
                rows.append({"outcome": name, "spec": spec, **r})
        print(f"  {name} done", flush=True)
    res = pd.DataFrame(rows)
    OUT.mkdir(exist_ok=True)
    path = OUT / f"first_regressions_{args.vocab}_{args.doc.replace('-', '')}.csv"
    res.round(5).to_csv(path, index=False)

    show = res.assign(sig=np.select([res.p_wild < .01, res.p_wild < .05, res.p_wild < .1], ["***", "**", "*"], ""))
    pd.set_option("display.width", 160)
    print(f"\nDocuments: {args.doc}   (coefficients in the outcome's units; p_wild = wild cluster bootstrap)\n")
    print(show[["outcome", "spec", "coef", "se_cluster", "p_cluster", "p_wild", "sig", "n", "firms", "mean_y"]]
          .round(4).to_string(index=False))
    print(f"\nSaved {path}")


if __name__ == "__main__":
    main()
