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

## Tasks
- [ ] Compute all measures for fiscal 2019 – Q3 2026 (Stage A: 20 firms)
- [ ] Check that measures behave as expected before 2022
- [ ] Regress each on AI score / exposure × post (with 10)

## Done when
Clear answer on whether disclosure becomes more homogeneous, with effect sizes.

## Layout
- `code/`
- `output/`
