# 07 · Homogenization of disclosure

**Research question:** RQ2 (H1 vs. H2)  ·  **Timing:** Phase 4 (M6–M9)

## Goal
Test whether AI makes disclosure more alike across firms and less firm-specific. This is the thesis's distinct contribution.

## Inputs
Clean text (03), AI score (04), industry classifications (SIC, Hoberg–Phillips TNIC).

## Outputs
Similarity and specificity measures per firm-quarter and document type; regression tables.

## Method
Peer similarity: cosine similarity of TF-IDF and sentence-embedding vectors to industry peers. Stickiness: year-over-year similarity (Brown & Tucker, 2011). Boilerplate (Lang & Stice-Lawrence, 2015). Specificity: share of named entities, numbers, dates (Hope, Hu & Lu, 2016). Information content: new, firm-specific words relative to prior filings.

## Run

```bash
python 07_homogenization/code/01_measures.py        # measures per document (about 10-15 min, mostly named entities)
python 07_homogenization/code/02_tests.py --vocab adj
python 07_homogenization/code/03_event_study.py      # high vs low AI exposure, six-month bins from 30 Nov 2022
python 07_homogenization/code/04_tables.py --vocab adj   # Tables 1-4, journal format (md, tex, csv)
python -m pytest 07_homogenization/code/test_hom.py   # offline tests
```

Stage A measures (narrative sentences only; definitions in `code/hom.py`):

| Measure | Definition | Homogenization means |
|---|---|---|
| `peer_sim` | TF-IDF cosine to other firms' documents, same type and calendar quarter | up |
| `own_sim` | TF-IDF cosine to the firm's own same-type document a year earlier | ambiguous: AI rewording lowers it, template reuse raises it |
| `boilerplate` | Lang & Stice-Lawrence (2015): words in sentences containing 4-grams used by 30-75% of firms that year | up |
| `specificity` | Hope, Hu & Lu (2016): words in named entities, dates, amounts, numbers | down |

`--embed` adds sentence-embedding versions of the two similarities (needs `sentence-transformers`). Industry peers (SIC, Hoberg-Phillips) wait for Stage B: with 20 firms the peer group is the whole sample.

Tests (`02_tests.py`, all documents, firm-clustered errors and wild cluster bootstrap): P post vs pre with firm FE; B post x high Babina AI exposure with firm and quarter FE; A AI share within firm. Output: `output/homogenization_tests_<vocab>.csv`, `output/homogenization_by_halfyear.csv/.png`.

## Tasks
- [x] Measures and tests written, tested offline (13 Dec 2026)
- [x] Compute all measures for fiscal 2019 – Q3 2026 (Stage A: 20 firms), 14 Dec 2026
- [x] Event study; boilerplate needs >= 10 documents per type-year
- [x] Event time in six-month bins from 30 Nov 2022 (calendar 2022H2 was mostly pre-ChatGPT); intervals for the re-centred contrast; trend test fitted on pre-period only (referee review, 14 Dec 2026)
- [ ] Rerun event study with corrected timing

**First run, 14 Dec 2026.** Own-prior-year similarity and boilerplate rise from 2020-21, before ChatGPT, so the significant pre/post changes (own_sim +4.0 pp, boilerplate +1.2 pp) are mostly earlier trends. Peer similarity and specificity are flat. DiD (17 firms): after ChatGPT, high-AI-exposure firms become more similar to other firms (+0.66 pp, p_wild 0.14); the own_sim gap (-2.4 pp, p_wild 0.11) comes from low-exposure firms reusing more text and was already closing before ChatGPT, so it is not evidence of AI rewriting. AI-style text is slightly less similar to peers (p 0.06), possibly mechanical (chatbot adjectives are rare in filings). 10-K boilerplate for 2019 (few 10-Ks filed that year) was an artefact; now left missing.
- [ ] Check that measures behave as expected before 2022
- [ ] Regress each on AI score / exposure × post (with 10)

## Done when
Clear answer on whether disclosure becomes more homogeneous, with effect sizes.

## Layout
- `code/`
- `output/`
