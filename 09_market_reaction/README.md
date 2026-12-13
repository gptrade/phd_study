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

## Status
Market measures (CAR [-1,+1], abnormal volume, volatility before/after) are built in `02_data_collection/code/08_build_panel.py`; first regressions run with the analyst outcomes in `08_analyst_forecasts/code/01_first_regressions.py`.

## Tasks
- [ ] Event windows [-1,+1] and [+2,+60]
- [ ] Spread and volume measures from CRSP daily
- [ ] ERC interacted with AI score

## Done when
Main market table and event-study figure.

## Layout
- `code/`
- `output/`
