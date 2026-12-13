"""Tests of homogenization (RQ2) on the document-level measures.

    python 07_homogenization/code/02_tests.py --vocab adj

For each measure (peer_sim, own_sim, boilerplate, specificity, and the embedding
versions if computed), three specifications, all documents, firm-clustered
errors and wild cluster bootstrap p-values (common/inference.py):

  P  pre/post:   m = b * post + log prose words + firm FE + document-type FE
                 Did the measure change after ChatGPT? Time is not controlled,
                 so a trend that began earlier also shows up here; the half-year
                 figure from 01_measures.py is the check.
  B  DiD:        m = b * (post x high AI exposure) + log words + firm FE + quarter FE + type FE
                 Did it change MORE for firms with a more AI-skilled workforce
                 before ChatGPT (Babina data; 17 firms)? Common time shocks absorbed.
  A  AI share:   m = b * AI share (pp) + log words + firm FE + quarter FE + type FE
                 Is AI-style text within a firm more homogeneous than its other text?

Measures are in percent (x100). Homogenization = peer_sim and boilerplate up,
specificity down. own_sim is two-sided: AI rewriting may lower it (new wording)
or raise it (template reuse).

Output (aggregate, committed): 07_homogenization/output/homogenization_tests_<vocab>.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from common.config import PROCESSED  # noqa: E402
from common.inference import wild_p  # noqa: E402

OUT = HERE.parent / "output"
MEASURES = ["peer_sim", "own_sim", "boilerplate", "specificity", "peer_sim_emb", "own_sim_emb"]
SPECS = {
    "P: post": ("post", " + C(ticker) + C(doc_type)"),
    "B: post x high exposure": ("post_x_high", " + C(ticker) + C(quarter) + C(doc_type)"),
    "A: AI share (pp)": ("ai_pp", " + C(ticker) + C(quarter) + C(doc_type)"),
}


def prepare(h: pd.DataFrame, scores: pd.DataFrame, exposure: pd.DataFrame) -> pd.DataFrame:
    d = h.merge(scores[["accession", "alpha"]], on="accession", how="left")
    d = d.merge(exposure, on="ticker", how="left")
    d["post"] = d["post"].astype(float)
    d["post_x_high"] = d.post * d.high_ai_exposure
    d["ai_pp"] = 100 * d.alpha
    d["log_words"] = np.log1p(d.n_prose_words)
    for m in MEASURES:
        if m in d:
            d[m] = 100 * d[m]
    return d


def run(d, measure, key, fe, draws):
    s = d[[measure, key, "log_words", "ticker", "quarter", "doc_type"]].dropna()
    if len(s) < 50 or s[key].nunique() < 2:
        return {}
    m = smf.ols(f"{measure} ~ {key} + log_words{fe}", data=s).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(s.ticker)[0]})
    j = m.model.exog_names.index(key)
    return {"coef": m.params[key], "se_cluster": m.bse[key], "p_cluster": m.pvalues[key],
            "p_wild": wild_p(m.model.exog, m.model.endog, pd.factorize(s.ticker)[0], j, draws),
            "n": len(s), "firms": s.ticker.nunique(), "mean_pre": s.loc[d.loc[s.index, "post"] == 0, measure].mean()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vocab", default="adj")
    ap.add_argument("--draws", type=int, default=999)
    args = ap.parse_args()

    h = pd.read_parquet(PROCESSED / "homogenization.parquet")
    scores = pd.read_parquet(PROCESSED / f"ai_score_{args.vocab}.parquet")
    exp = pd.read_csv(PROCESSED / "ai_exposure.csv")
    exp = exp.rename(columns={exp.columns[0]: "ticker"})[["ticker", "ai_share_pre"]]
    exp["high_ai_exposure"] = (exp.ai_share_pre > exp.ai_share_pre.median()).astype(float).where(exp.ai_share_pre.notna())
    d = prepare(h, scores, exp[["ticker", "high_ai_exposure"]])

    rows = []
    for m in [m for m in MEASURES if m in d and d[m].notna().any()]:
        for spec, (key, fe) in SPECS.items():
            r = run(d, m, key, fe, args.draws)
            if r:
                rows.append({"measure": m, "spec": spec, **r})
        print(f"  {m} done", flush=True)
    res = pd.DataFrame(rows)
    OUT.mkdir(exist_ok=True)
    path = OUT / f"homogenization_tests_{args.vocab}.csv"
    res.round(5).to_csv(path, index=False)

    res["sig"] = np.select([res.p_wild < .01, res.p_wild < .05, res.p_wild < .1], ["***", "**", "*"], "")
    pd.set_option("display.width", 160)
    print("\nAll documents; measures in percent; p_wild = wild cluster bootstrap\n")
    print(res[["measure", "spec", "coef", "se_cluster", "p_wild", "sig", "n", "firms", "mean_pre"]]
          .round(4).to_string(index=False))
    print(f"\nSaved {path}")


if __name__ == "__main__":
    main()
