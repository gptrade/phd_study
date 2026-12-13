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

## Run

```bash
python 08_analyst_forecasts/code/01_first_regressions.py --vocab adj            # earnings releases (main)
python 08_analyst_forecasts/code/01_first_regressions.py --vocab adj --doc all  # all document types
python -m pytest 08_analyst_forecasts/code/test_first_regressions.py            # offline tests
```

First regressions for analyst and market outcomes together (the market outcomes belong to folder 09 but share the panel): (A) outcome on the document's AI share; (B) difference-in-differences, post-ChatGPT x high pre-ChatGPT AI exposure (Babina data). Firm and year-quarter fixed effects; firm-clustered errors plus a wild cluster bootstrap p-value, because 17-20 clusters are few. Output: `output/first_regressions_<vocab>_<doc>.csv`.

## Tasks
- [x] Build the forecast windows around each filing (`02_data_collection/code/08_build_panel.py`)
- [ ] First regressions on the 20-firm panel
- [ ] Main regressions with firm and industry × year fixed effects
- [ ] Split by analyst experience and broker size (for Paper 2)

## Done when
Main analyst table and event-study figure.

## Layout
- `code/`
- `output/`
