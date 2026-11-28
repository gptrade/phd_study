# 03 · Text processing

**Research question:** All  ·  **Timing:** Phase 1 (M2–M3)

## Goal
Turn raw filings into clean, comparable text for scoring and similarity measures.

## Inputs
Raw 10-K and Exhibit 99.1 files from 02.

## Outputs
`data/processed/mdna.parquet` and `releases.parquet`: one row per document with clean text, word count and section flags.

## Method
Strip HTML/XBRL, remove tables and exhibits, extract Item 7 (MD&A) with regex plus fallbacks, keep risk factors (Item 1A) separately for later tests. Lower-case, keep sentences for burstiness. Flag documents with failed extraction instead of dropping them silently.

## Tasks
- [ ] MD&A extractor with unit tests on 50 hand-checked filings
- [ ] Earnings-release cleaner (remove financial tables, safe-harbor boilerplate kept as a flag)
- [ ] Quality report: extraction success rate and word counts by year
- [ ] Tokenizer and vocabulary shared with 04 and 07

## Done when
Extraction succeeds for ≥ 95% of filings; the hand-checked sample matches.

## Layout
- `code/`
- `output/`
