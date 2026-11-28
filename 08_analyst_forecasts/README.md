# 08 · Analyst forecast outcomes

**Research question:** RQ3  ·  **Timing:** Phase 4 (M7–M10)

## Goal
Test whether AI-assisted disclosure helps or hurts analysts.

## Inputs
I/B/E/S detail and summary; filing dates; AI score.

## Outputs
Analyst-outcome panel and regression tables.

## Method
Absolute forecast error and dispersion scaled by price, measured after the filing and before the next earnings date; forecast revisions after the filing; number of analysts. Clarity (H1) predicts lower error and dispersion; Boilerplate (H2) predicts higher dispersion.

## Tasks
- [ ] Build the forecast windows around each filing
- [ ] Main regressions with firm and industry × year fixed effects
- [ ] Split by analyst experience and broker size (for Paper 2)

## Done when
Main analyst table and event-study figure.

## Layout
- `code/`
- `output/`
