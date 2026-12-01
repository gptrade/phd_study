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

## Run (Stage A, zero cost)

From the repository root in the PyCharm Terminal:

```bash
python 04_ai_score/code/01_make_passages.py            # pre-ChatGPT passages and their roles

python -m pip install mlx-lm                           # once; Apple Silicon only, no admin needed
python 04_ai_score/code/02_generate_ai_text.py --model mlx:mlx-community/Qwen2.5-7B-Instruct-4bit --limit 5   # test
python 04_ai_score/code/02_generate_ai_text.py --model mlx:mlx-community/Qwen2.5-7B-Instruct-4bit             # full run

# optional second source, Google's free tier (GEMINI_API_KEY in .env):
python 04_ai_score/code/02_generate_ai_text.py --model gemini:gemini-2.5-flash
```

- **Passages:** only documents filed before 30 Nov 2022, cut into 120-350-word passages; legal boilerplate (forward-looking-statement and safe-harbor language, non-GAAP disclaimers, webcast notices) is dropped, about 1.5% of MD&A passages. Whole documents go to `human_ref` (60%), `ai_source` (20%) or `validation` (20%), so no document is used twice.
- **AI corpus (Liang et al. 2024 method):** the model first writes brief notes on a passage in its own short phrases, then writes a fluent paragraph of the original length (±15%) from those notes only, so the wording is the model's own. Prompt version v2 (30 Nov 2026); each prompt version writes to its own file. `--mode polish` (the model edits the original paragraph) is a robustness variant.
- **Default size:** 600 passages per document type (10-K, 10-Q, ER), 1,800 in all, balanced across firms. Locally that is an overnight run; on Gemini's free tier the script stops at the daily limit and continues when run again.
- **Output:** `data/interim/ai_corpus/<model>_<mode>.jsonl`, one line per passage with the model name, prompt version and time, for the methods section.
- **Why two sources:** firms most likely used commercial assistants (ChatGPT, Copilot). A commercial-family model (Gemini) plus an open model (Qwen) keeps the score from fitting one model's style; scores built from each source separately are a robustness check.
- Model names change; any `mlx-community/...-Instruct-4bit` repository on Hugging Face, or any model listed in Google AI Studio, can be passed to `--model`.

## Run: building the score (after the AI corpus exists)

```bash
python -m pip install spacy matplotlib && python -m spacy download en_core_web_sm   # once
python 04_ai_score/code/03_fit_distributions.py --vocab adj           # word frequencies, human vs AI
python 05_score_validation/code/01_synthetic_mixtures.py --vocab adj  # known-share recovery test
python 04_ai_score/code/04_score_documents.py --vocab adj             # every document + quarterly figure
```

- **Estimator (Liang et al. 2024):** sentence-level word occurrence; p_w from deduplicated `human_ref` sentences, q_w from 80% of the AI passages (20% held out). A group of sentences is a mixture with AI share alpha, estimated by maximum likelihood (concave; bisection), 95% bootstrap interval.
- **Vocabularies:** `adj` (main, as in Liang et al.), `adv`, `verb`, `content` (robustness).
- **In-sample flag:** documents whose passages fitted the model are excluded from time-series results; pre-ChatGPT comparisons use `validation` documents only.
- **Validation:** mixtures of held-out human and AI sentences at known shares (0-50%), 200 and 1,000 sentences; pass if mean error <= 5 pp.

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
