# 04 · AI-use score

**Research question:** RQ1 (measurement)  ·  **Timing:** Phase 2 (M3–M6)

## Goal
Estimate the share of LLM-modified text in each firm-quarter's MD&A (10-K, 10-Q) and earnings releases.

## Inputs
Clean text from 03.

## Outputs
`data/processed/ai_score.parquet`: firm-quarter AI share by document type with a standard error.

## Method
Distributional estimator of Liang et al. (2024): build a human reference corpus from pre-2022 filings and an AI reference corpus by having an LLM rewrite or expand pre-2022 text (outline → full text). Estimate word-occurrence distributions for both, then find the mixture share α that maximises the likelihood of the target documents. Complements: burstiness and sentence-length variance; perplexity from a causal model (e.g. GPT-2 family) only as a robustness score, since filing boilerplate has low perplexity even without AI.

## Tasks
- [ ] Human reference corpus: random pre-2022 MD&As, held out from the test set
- [ ] AI reference corpus: generate with 2–3 different LLMs to avoid fitting one model's style
- [ ] Vocabulary choice (adjectives/adverbs vs. all words) and its sensitivity
- [ ] Decide the scoring unit: firm-quarter vs. firm-year vs. pooled groups (see ROADMAP §4.3)
- [ ] Bootstrap standard errors

## Done when
Score is computed for the full panel with standard errors, and passes the tests in 05.

## Layout
- `code/`
- `output/`
