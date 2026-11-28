# 10 · Identification

**Research question:** RQ2, RQ3  ·  **Timing:** Phase 4 (M6–M10)

## Goal
Move from correlation to a causal estimate.

## Inputs
Panels from 06–09; exposure data from 02.

## Outputs
Main DiD tables, event-study plots, IV tables, placebo tables.

## Method
Reduced form: Y = β·(Exposure_i × Post_t) + controls + firm FE + industry × year FE. 2SLS: instrument AIScore_it with Exposure_i × Post_t. Event study with yearly leads and lags. Placebos: unscripted earnings-call Q&A (AI cannot draft it in advance); fake treatment dates; firms with no exposure. Standard errors clustered by firm (and industry for robustness).

## Tasks
- [ ] Settle the treatment definition (ROADMAP §4.1)
- [ ] Event-study plot: flat pre-trends
- [ ] First-stage strength (F-statistic)
- [ ] Q&A placebo using transcripts
- [ ] Control for the 2020 SEC MD&A amendments

## Done when
Results stable across reduced form, 2SLS and event study; placebos are null.

## Layout
- `code/`
- `output/`
