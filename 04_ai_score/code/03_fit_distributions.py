"""Step 3 of the AI score: estimate word-occurrence probabilities for human
and AI sentences.

    python 04_ai_score/code/03_fit_distributions.py --vocab adj
    python 04_ai_score/code/03_fit_distributions.py --vocab content

Human (p): sentences of "human_ref" passages (pre-ChatGPT). Sentences repeated
  verbatim across filings are counted once, so template text cannot dominate.
AI (q):    sentences of the generated AI passages (data/interim/ai_corpus,
  files matching --ai, default all prompt-v4 draft files). 20% of AI passages
  are held out (by a stable hash of passage_id) for validation in
  05_score_validation and never used here.

Outputs (data/processed/):
  ai_model_<vocab>.parquet   word, n_human, n_ai, p, q, log_ratio
  ai_model_<vocab>.json      sentence counts, AI files used, hold-out passage ids
Prints the words most typical of AI and of human text: a quick face-validity check.
"""
import argparse
import glob
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from common.config import INTERIM, PROCESSED, SEED  # noqa: E402
from wordfreq import Tokenizer, fit, sentences, stable_split  # noqa: E402

HOLDOUT_SHARE = 0.20


def load_ai(pattern: str) -> pd.DataFrame:
    files = sorted(glob.glob(str(INTERIM / "ai_corpus" / pattern)))
    if not files:
        sys.exit(f"No AI corpus files match {pattern} in {INTERIM / 'ai_corpus'}")
    rows = [json.loads(line) for f in files for line in open(f, encoding="utf-8") if line.strip()]
    df = pd.DataFrame(rows).drop_duplicates("passage_id")
    df.attrs["files"] = [Path(f).name for f in files]
    return df


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--vocab", default="adj", choices=["adj", "adv", "verb", "content"])
    a.add_argument("--ai", default="*_draft_v4.jsonl", help="file pattern in data/interim/ai_corpus")
    a.add_argument("--min-count", type=int, default=5)
    args = a.parse_args()

    passages = pd.read_parquet(PROCESSED / "passages.parquet")
    human_sents = list(dict.fromkeys(s for t in passages[passages.role == "human_ref"].text for s in sentences(t)))

    ai = load_ai(args.ai)
    ai["holdout"] = [stable_split(pid, HOLDOUT_SHARE, SEED) for pid in ai.passage_id]
    ai_sents = [s for t in ai[~ai.holdout].ai_text for s in sentences(t)]

    tok = Tokenizer(args.vocab)
    print(f"Tagging {len(human_sents):,} human and {len(ai_sents):,} AI sentences ({args.vocab})...")
    table = fit(tok(human_sents), tok(ai_sents), min_count=args.min_count)

    out = PROCESSED / f"ai_model_{args.vocab}"
    table.to_parquet(out.with_suffix(".parquet"), index=False)
    meta = {"vocab": args.vocab, "n_words": len(table), "min_count": args.min_count,
            "n_human_sentences": len(human_sents), "n_ai_sentences": len(ai_sents),
            "ai_files": ai.attrs["files"], "ai_models": sorted(ai.model.unique()),
            "holdout_passage_ids": sorted(ai[ai.holdout].passage_id)}
    out.with_suffix(".json").write_text(json.dumps(meta, indent=1))

    show = table[(table.n_human + table.n_ai) >= 20]
    fmt = lambda d: ", ".join(f"{w} ({r:+.1f})" for w, r in zip(d.word, d.log_ratio))  # noqa: E731
    print(f"\nVocabulary: {len(table):,} words. Log ratio = log(q/p); positive = typical of AI text.")
    print("\nMost AI-typical:   ", fmt(show.head(30)))
    print("\nMost human-typical:", fmt(show.tail(30).iloc[::-1]))
    print(f"\nAI passages held out for validation: {int(ai.holdout.sum())} of {len(ai)}")
    print(f"Saved {out.with_suffix('.parquet')}")


if __name__ == "__main__":
    main()
