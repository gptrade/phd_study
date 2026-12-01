"""Validation 1: does the estimator recover a KNOWN share of AI sentences?

    python 05_score_validation/code/01_synthetic_mixtures.py --vocab adj

Pools never used to fit the model:
  human: sentences of "validation" passages (pre-ChatGPT), excluding verbatim
         template passages (recur_share >= 0.95), which may also sit in
         human_ref (see README, lessons from Stage A)
  AI:    sentences of the 20% held-out AI passages
For each true share alpha in {0, 2, 5, 10, 20, 30, 50}% and each sample size
(200 sentences ~ one 10-Q MD&A; 1,000 ~ a firm-year), draw 50 random mixtures
and estimate alpha. Pass test (ROADMAP checkpoint): mean error within
+/- 5 percentage points at every alpha.

Output: 05_score_validation/output/synthetic_mixtures_<vocab>.csv
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "04_ai_score" / "code"))
sys.path.insert(0, str(ROOT))
from common.config import INTERIM, PROCESSED, SEED  # noqa: E402
from wordfreq import Model, Tokenizer, mle_alpha, sentences  # noqa: E402

ALPHAS = [0.0, 0.02, 0.05, 0.10, 0.20, 0.30, 0.50]
SIZES = [200, 1000]
REPS = 50
OUT = HERE.parent / "output"


def simulate(lr_human: np.ndarray, lr_ai: np.ndarray, alphas=ALPHAS, sizes=SIZES, reps=REPS,
             seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for n in sizes:
        for a in alphas:
            k = int(round(a * n))
            est = [mle_alpha(np.concatenate([rng.choice(lr_ai, k, replace=True),
                                             rng.choice(lr_human, n - k, replace=True)])) for _ in range(reps)]
            est = np.array(est)
            rows.append({"n_sentences": n, "true_alpha": a, "mean_est": est.mean(), "bias": est.mean() - a,
                         "sd": est.std(), "rmse": np.sqrt(((est - a) ** 2).mean())})
    return pd.DataFrame(rows)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--vocab", default="adj", choices=["adj", "adv", "verb", "content"])
    args = p.parse_args()

    table = pd.read_parquet(PROCESSED / f"ai_model_{args.vocab}.parquet")
    meta = json.loads((PROCESSED / f"ai_model_{args.vocab}.json").read_text())
    model, tok = Model(table), Tokenizer(args.vocab)

    passages = pd.read_parquet(PROCESSED / "passages.parquet")
    val = passages[(passages.role == "validation") & (passages.recur_share < 0.95)]
    human = list(dict.fromkeys(s for t in val.text for s in sentences(t)))

    ai_rows = []
    for f in meta["ai_files"]:
        ai_rows += [json.loads(line) for line in open(INTERIM / "ai_corpus" / f, encoding="utf-8") if line.strip()]
    hold = set(meta["holdout_passage_ids"])
    ai = [s for r in ai_rows if r["passage_id"] in hold for s in sentences(r["ai_text"])]

    print(f"Pools: {len(human):,} human validation sentences, {len(ai):,} held-out AI sentences")
    res = simulate(model.log_ratio(tok(human)), model.log_ratio(tok(ai)))
    OUT.mkdir(exist_ok=True)
    res.round(4).to_csv(OUT / f"synthetic_mixtures_{args.vocab}.csv", index=False)

    show = res.assign(**{c: (100 * res[c]).round(1) for c in ["true_alpha", "mean_est", "bias", "sd", "rmse"]})
    print("\nKnown vs estimated AI share, percentage points (50 draws each):")
    print(show.to_string(index=False))
    worst = res.bias.abs().max()
    print(f"\nLargest mean error: {100 * worst:.1f} pp -> {'PASS' if worst <= 0.05 else 'FAIL'} (target <= 5 pp)")


if __name__ == "__main__":
    main()
