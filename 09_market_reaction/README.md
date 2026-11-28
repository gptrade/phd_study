# 09 · Market outcomes

**Research question:** RQ3  ·  **Timing:** Phase 4 (M7–M10)

## Goal
Test the effect on price discovery and information asymmetry.

## Inputs
CRSP daily; filing and earnings dates; AI score.

## Outputs
Market-outcome panel and regression tables.

## Method
Idiosyncratic volatility (residuals from Fama–French 3-factor model) around filings; abnormal trading volume; bid-ask spread as the information-asymmetry proxy; earnings response coefficient; post-announcement drift.

## Tasks
- [ ] Event windows [-1,+1] and [+2,+60]
- [ ] Spread and volume measures from CRSP daily
- [ ] ERC interacted with AI score

## Done when
Main market table and event-study figure.

## Layout
- `code/`
- `output/`
