# 12 · BIST / KAP extension (Paper 3)

**Research question:** Emerging-market test  ·  **Timing:** Phase 7 (M15–M24)

## Goal
Test the same hypotheses in Turkey, where disclosure is in Turkish and the analyst base is thinner.

## Inputs
KAP financial reports and material event disclosures; BIST prices; analyst forecasts (Refinitiv or Finnet).

## Outputs
Turkish AI score, BIST panel, Paper 3 results.

## Method
Build Turkish human and AI reference corpora from pre-2022 KAP texts; re-run the distributional estimator in Turkish. Same outcome measures where data allows; spreads and idiosyncratic volatility from BIST data. Use English-language KAP versions where firms publish them as a cross-check.

## Tasks
- [ ] KAP scraper and document inventory
- [ ] Turkish tokenization (morphology matters: test stemming vs. none)
- [ ] Turkish AI reference corpus with 2+ LLMs
- [ ] Analyst data source decision

## Done when
Paper 3 draft.

## Layout
- `code/`
- `output/`
