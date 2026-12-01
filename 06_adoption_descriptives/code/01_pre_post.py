"""RQ1 first test: is the AI share higher after ChatGPT than before?

    python 06_adoption_descriptives/code/01_pre_post.py --vocab adj

Before = pre-ChatGPT documents NOT used to fit the model (role "validation"),
so their score is an honest measure of the estimator's false-positive level
on human text. After = all documents filed on or after 30 Nov 2022.

For each document type and all types together: pooled AI share before and
after, the difference, and a 95% interval and one-sided p-value from
resampling whole documents (1,000 draws, separately in each period). Also
the share by half-year, which is less noisy than the quarterly figure.

Outputs (aggregate, shareable): 06_adoption_descriptives/output/
  pre_post_<vocab>.csv, by_halfyear_<vocab>.csv
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "04_ai_score" / "code"))
sys.path.insert(0, str(ROOT))
from common.config import PROCESSED, SEED  # noqa: E402
from wordfreq import cluster_bootstrap, mle_alpha  # noqa: E402

OUT = HERE.parent / "output"
DRAWS = 1000


def pooled(groups):
    return mle_alpha(np.concatenate(groups)) if groups else np.nan


def pre_post(scores: pd.DataFrame, lrs: dict, draws: int = DRAWS, seed: int = SEED) -> pd.DataFrame:
    rows = []
    sets = [(dt, scores[scores.doc_type == dt]) for dt in sorted(scores.doc_type.unique())] + [("all", scores)]
    for dt, s in sets:
        pre = [lrs[a] for a in s[~s.post & ~s.in_sample].accession if len(lrs[a])]
        post = [lrs[a] for a in s[s.post].accession if len(lrs[a])]
        b_pre = cluster_bootstrap(pre, n=draws, seed=seed)
        b_post = cluster_bootstrap(post, n=draws, seed=seed + 1)
        diff = b_post - b_pre if len(b_pre) and len(b_post) else np.array([np.nan])
        rows.append({"doc_type": dt, "n_docs_pre": len(pre), "n_docs_post": len(post),
                     "alpha_pre": pooled(pre), "alpha_post": pooled(post),
                     "diff": pooled(post) - pooled(pre),
                     "diff_lo": np.nanpercentile(diff, 2.5), "diff_hi": np.nanpercentile(diff, 97.5),
                     "p_one_sided": float(np.mean(diff <= 0))})
    return pd.DataFrame(rows)


def by_halfyear(scores: pd.DataFrame, lrs: dict, draws: int = 300, seed: int = SEED) -> pd.DataFrame:
    s = scores[~scores.in_sample].copy()
    d = pd.to_datetime(s.filing_date)
    s["half"] = d.dt.year.astype(str) + "H" + np.where(d.dt.month <= 6, "1", "2")
    rows = []
    for (dt, h), g in s.groupby(["doc_type", "half"]):
        groups = [lrs[a] for a in g.accession if len(lrs[a])]
        b = cluster_bootstrap(groups, n=draws, seed=seed)
        rows.append({"doc_type": dt, "half": h, "n_docs": len(groups), "alpha": pooled(groups),
                     "lo": np.percentile(b, 2.5) if len(b) else np.nan,
                     "hi": np.percentile(b, 97.5) if len(b) else np.nan})
    return pd.DataFrame(rows)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--vocab", default="adj")
    a = p.parse_args()
    scores = pd.read_parquet(PROCESSED / f"ai_score_{a.vocab}.parquet")
    lr = pd.read_parquet(PROCESSED / f"ai_logratios_{a.vocab}.parquet")
    lrs = {acc: np.asarray(v, dtype=float) for acc, v in zip(lr.accession, lr.log_ratio)}

    res = pre_post(scores, lrs)
    half = by_halfyear(scores, lrs)
    OUT.mkdir(exist_ok=True)
    res.round(5).to_csv(OUT / f"pre_post_{a.vocab}.csv", index=False)
    half.round(5).to_csv(OUT / f"by_halfyear_{a.vocab}.csv", index=False)

    pct = ["alpha_pre", "alpha_post", "diff", "diff_lo", "diff_hi"]
    show = res.assign(**{c: (100 * res[c]).round(2) for c in pct}).round({"p_one_sided": 3})
    print("AI share before vs after ChatGPT, % of sentences (95% interval from resampling documents):\n")
    print(show.to_string(index=False))
    print("\nBy half-year (%, out-of-sample documents):\n")
    hshow = half.assign(**{c: (100 * half[c]).round(2) for c in ["alpha", "lo", "hi"]})
    print(hshow.pivot(index="half", columns="doc_type", values="alpha").to_string())
    print(f"\nSaved to {OUT}")


if __name__ == "__main__":
    main()
