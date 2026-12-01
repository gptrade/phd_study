"""Step 4 of the AI score: estimate the AI share of every document, and of each
quarter across firms.

    python 04_ai_score/code/04_score_documents.py --vocab adj

Per document (MD&A of a 10-K/10-Q, or an earnings release): alpha with a 95%
bootstrap interval. Documents whose passages were used to fit the model
(roles human_ref / ai_source) are marked in_sample: their pre-ChatGPT score
is biased towards zero, so time-series results use out-of-sample documents
only (pre-ChatGPT "validation" documents and every post-ChatGPT document).

Per quarter and document type: sentences pooled across firms (out-of-sample
documents), alpha with a 95% interval from resampling whole documents
(sentences within a filing are not independent): the first picture of adoption.

Outputs:
  data/processed/ai_score_<vocab>.parquet              one row per document
  data/processed/ai_logratios_<vocab>.parquet          per-sentence log ratios (for 06 tests)
  04_ai_score/output/ai_share_by_quarter_<vocab>.csv   quarterly series (aggregate, shareable)
  04_ai_score/output/ai_share_by_quarter_<vocab>.png   figure (needs matplotlib)
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from common.config import CHATGPT_RELEASE, PROCESSED, SEED  # noqa: E402
from wordfreq import Model, Tokenizer, bootstrap, cluster_bootstrap, mle_alpha, sentences  # noqa: E402

OUT = HERE.parent / "output"


def quarterly(docs: pd.DataFrame, lrs: dict) -> pd.DataFrame:
    rows = []
    oos = docs[~docs.in_sample]
    for (dt, q), g in oos.groupby(["doc_type", "quarter"]):
        groups = [lrs[a] for a in g.accession if len(lrs[a])]
        lr = np.concatenate(groups) if groups else np.array([])
        draws = cluster_bootstrap(groups, n=300, seed=SEED)          # resample documents, not sentences
        lo, hi = (np.percentile(draws, [2.5, 97.5]) if len(draws) else (np.nan, np.nan))
        rows.append({"doc_type": dt, "quarter": q, "n_docs": len(g), "n_firms": g.ticker.nunique(),
                     "n_sentences": len(lr), "alpha": mle_alpha(lr), "lo": lo, "hi": hi})
    return pd.DataFrame(rows)


def plot(q: pd.DataFrame, path: Path, vocab: str) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("(matplotlib not installed: python -m pip install matplotlib, then re-run for the figure)")
        return
    fig, ax = plt.subplots(figsize=(10, 5))
    colors = {"10-K": "#1f4e79", "10-Q": "#2e86c1", "ER": "#d35400"}
    for dt, g in q.groupby("doc_type"):
        x = pd.PeriodIndex(g.quarter, freq="Q").to_timestamp()
        ax.plot(x, 100 * g.alpha, marker="o", ms=3, label=dt, color=colors.get(dt))
        ax.fill_between(x, 100 * g.lo, 100 * g.hi, alpha=0.15, color=colors.get(dt))
    ax.axvline(pd.Timestamp(CHATGPT_RELEASE), color="grey", ls="--", lw=1)
    ax.text(pd.Timestamp(CHATGPT_RELEASE), ax.get_ylim()[1] * 0.95, " ChatGPT", color="grey", va="top")
    ax.set_ylabel("Estimated AI-modified share of sentences (%)")
    ax.set_title(f"AI-modified share of disclosure text, 20 largest Nasdaq firms (vocabulary: {vocab})")
    ax.legend(title="Document")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    print(f"Figure: {path}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--vocab", default="adj", choices=["adj", "adv", "verb", "content"])
    p.add_argument("--boot", type=int, default=100, help="bootstrap draws per document")
    args = p.parse_args()

    model = Model(pd.read_parquet(PROCESSED / f"ai_model_{args.vocab}.parquet"))
    tok = Tokenizer(args.vocab)
    docs = pd.read_parquet(PROCESSED / "text_docs.parquet")
    docs = docs[docs.status == "ok"].copy()
    passages = pd.read_parquet(PROCESSED / "passages.parquet")
    used = set(passages[passages.role.isin(["human_ref", "ai_source"])].accession)
    docs["in_sample"] = docs.accession.isin(used)
    docs["post"] = docs.filing_date >= CHATGPT_RELEASE
    docs["quarter"] = pd.PeriodIndex(pd.to_datetime(docs.filing_date), freq="Q").astype(str)

    lrs, rows = {}, []
    print(f"Scoring {len(docs):,} documents...")
    for i, d in enumerate(docs.itertuples(), 1):
        lr = model.log_ratio(tok(sentences(d.text)))
        lrs[d.accession] = lr
        lo, hi = bootstrap(lr, n=args.boot, seed=SEED)
        rows.append({"accession": d.accession, "n_sentences": len(lr), "alpha": mle_alpha(lr), "lo": lo, "hi": hi})
        if i % 100 == 0:
            print(f"  {i}/{len(docs)}")
    scores = docs.drop(columns=["text"]).merge(pd.DataFrame(rows), on="accession")
    scores.to_parquet(PROCESSED / f"ai_score_{args.vocab}.parquet", index=False)
    pd.DataFrame({"accession": list(lrs), "log_ratio": [v.tolist() for v in lrs.values()]}).to_parquet(
        PROCESSED / f"ai_logratios_{args.vocab}.parquet", index=False)   # per-sentence, for tests in 06

    q = quarterly(scores, lrs)
    OUT.mkdir(exist_ok=True)
    q.round(4).to_csv(OUT / f"ai_share_by_quarter_{args.vocab}.csv", index=False)
    plot(q, OUT / f"ai_share_by_quarter_{args.vocab}.png", args.vocab)

    oos = scores[~scores.in_sample]
    summ = oos.groupby(["doc_type", "post"]).alpha.agg(["count", "mean", "median"]).mul([1, 100, 100]).round(2)
    print("\nMean / median AI share per document (%), out-of-sample, before vs after ChatGPT:")
    print(summ.to_string())
    print(f"\nSaved {PROCESSED / f'ai_score_{args.vocab}.parquet'}")


if __name__ == "__main__":
    main()
