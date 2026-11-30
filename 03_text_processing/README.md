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

## Extraction rules (from real filings of the 20 sample firms)
- **10-K:** Item 7 heading to the next Item 7A / Item 8 heading; **10-Q:** Item 2 to Item 3 / Item 4. Only short lines that begin with the heading count, so tables of contents and cross-references inside sentences are ignored.
- **Stop inside the Item:** the section also ends at the first financial-statement heading (PepsiCo prints its statements inside Item 7) or a "Risk Factors" heading (Qualcomm's 10-Q MD&A, 2019-24), but only from 1,000 words in.
- **Cross-reference-index filers** (Intel, Honeywell): no Item headings in the text, so the MD&A chapter title is used, up to the next chapter (market risk, risk factors, financial statements). `method = chapter` in the output.
- **Known limit:** Honeywell prints *Liquidity and Capital Resources* as a separate chapter after Risk Factors; it is not included, so Honeywell's MD&A is narrower than other firms' but consistent across years.
- **Releases:** the document typed `EX-99.1` in the 8-K submission file.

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
