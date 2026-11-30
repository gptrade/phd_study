# 05 · Score validation

**Research question:** RQ1 (measurement)  ·  **Timing:** Phase 2 (M4–M6)

## Goal
Show the AI score measures what it claims, so referees accept it.

## Inputs
Scores from 04; held-out pre-2022 text.

## Outputs
Validation tables and figures for the paper's measurement section.

## Method
(1) Synthetic mixtures: blend known shares of human and AI text, check the estimator recovers them. (2) Time placebo: no jump at fake dates before Nov 2022. (3) Hand-labelled sample: a few hundred paragraphs labelled by two coders. (4) Compare with commercial detectors and with the approach of the close papers.

## Lessons from Stage A (Dec 2026)
- **Verbatim repeats across filings:** at least a quarter of 10-Q and release passages reappear word for word in another filing of the same firm. Roles are assigned per document, so a copied paragraph can sit in both `human_ref` and `validation`. Before any accuracy test, drop validation passages with `recur_share >= 0.95`, or deduplicate across roles, otherwise accuracy is overstated.
- Follow Babina et al. (2024) validation steps: time series, industry pattern, manual inspection of top-scored passages, rank correlation between independently built scores (Qwen-based vs Gemini-based).

## Tasks
- [ ] Synthetic recovery test at 0, 5, 10, 25, 50% AI shares
- [ ] Fake-date placebo (e.g. Nov 2020, Nov 2021)
- [ ] Labelling protocol and inter-coder agreement
- [ ] Comparison with at least one commercial detector

## Done when
Recovery error within ±5 pp; no placebo jump; agreement with hand labels reported.

## Layout
- `code/`
- `output/`
