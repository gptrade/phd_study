# Results log (Stage A, 20 firms)

Numbers as printed by the scripts on the author's machine. Licensed WRDS data and
derived panels are not in the repository; this file is the record of results.
Newest first.

## 2026-12-14 · RQ2 final Stage A run: event time and Tables 1-4

Tables: `07_homogenization/output/tables/tables.md`; figure: `07_homogenization/output/event_study_2026-12-14.png`.

Event study on six-month bins from 30 Nov 2022 (17 firms, 8 high):

| Measure | Pre-trend F (p) | DiD (p_wild) | Post gap minus pre-trend projection (p) | Pre slope per bin |
|---|---|---|---|---|
| peer_sim | 1.25 (0.333) | +0.631 (0.171) | -0.127 (0.729) | +0.097 |
| own_sim | 0.73 (0.610) | -2.411 (0.099) | +1.119 (0.729) | -0.510 |
| boilerplate | 1.99 (0.121) | +0.364 (0.790) | +0.342 (0.790) | +0.002 |
| specificity | 1.26 (0.328) | +0.033 (0.972) | +0.082 (0.959) | -0.005 |

Table 2 (pre/post, firm + type FE): own_sim +4.05*** falls to +1.16* with a linear time trend; boilerplate +1.32** to +0.36; peer_sim +0.34 to +0.09; specificity n.s.
Table 3 (DiD, bin FE): peer_sim +0.63 (p 0.17) to -0.01 (p 0.95) with a high-exposure trend; own_sim -2.41* (p 0.10) to +0.29; boilerplate, specificity n.s.
Table 4 (AI share, out-of-sample, 764 docs): peer_sim -0.218* (p 0.052); others n.s.

Conclusion for Stage A: no homogenization effect of ChatGPT survives time trends; pre/post changes are earlier trends; the AI-exposure gap in peer similarity continues a pre-2022 drift. AI-style text is slightly less similar to peers (likely mechanical: chatbot adjectives are rare in filings).

## 2026-12-14 · Referee review and pre-trend tests

Full review: `docs/reviews/2026-12-14_advisor_referee_review.md`.

Pre-trend tests (commit 9cb418b: calendar half-years, trend fitted on all periods; event-time rerun pending), 17 firms:

| Measure | Pre-trend F (p) | DiD (p_wild) | DiD + high-exposure linear trend (p_wild) |
|---|---|---|---|
| peer_sim | 1.06 (0.427) | +0.687 (0.167) | +0.066 (0.841) |
| own_sim | 0.99 (0.440) | -2.719 (0.109) | -0.635 (0.747) |
| boilerplate | 1.87 (0.149) | +0.311 (0.806) | -0.518 (0.571) |
| specificity | 0.64 (0.694) | -0.169 (0.843) | -0.048 (0.947) |

Reading: no homogenization effect survives a differential trend; the peer_sim gap is a continuation of an earlier drift. Stage A has no robust RQ2 result.

## 2026-12-14 · RQ2 homogenization (07_homogenization)

Measures on narrative sentences of 1,240 documents (definitions in `07_homogenization/code/hom.py`).

Means before / after ChatGPT (filing date 30 Nov 2022):

| Doc | peer_sim pre | post | own_sim pre | post | boilerplate pre | post | specificity pre | post |
|---|---|---|---|---|---|---|---|---|
| 10-K | 0.2927 | 0.2873 | 0.8197 | 0.8562 | 0.1031 | 0.0992 | 0.1278 | 0.1327 |
| 10-Q | 0.2529 | 0.2585 | 0.7812 | 0.8348 | 0.0899 | 0.1020 | 0.1817 | 0.1885 |
| ER | 0.1884 | 0.1902 | 0.7526 | 0.7841 | 0.0756 | 0.0919 | 0.1657 | 0.1654 |

Tests, all documents, measures in percent, firm FE (+ quarter FE in B and A), log prose words, wild cluster bootstrap:

| Measure | Spec | Coef | SE cl. | p_wild | N | Firms | Pre mean |
|---|---|---|---|---|---|---|---|
| peer_sim | P: post | 0.339 | 0.206 | 0.145 | 1239 | 20 | 22.49 |
| peer_sim | B: post x high exposure | 0.664 | 0.430 | 0.144 | 1053 | 17 | 22.37 |
| peer_sim | A: AI share (pp) | -0.212 | 0.102 | 0.060 | 1239 | 20 | 22.49 |
| own_sim | P: post | 4.047 | 0.726 | 0.000 | 1080 | 20 | 77.09 |
| own_sim | B: post x high exposure | -2.362 | 1.452 | 0.105 | 918 | 17 | 78.14 |
| own_sim | A: AI share (pp) | -0.408 | 0.387 | 0.414 | 1080 | 20 | 77.09 |
| boilerplate | P: post | 1.172 | 0.568 | 0.043 | 1240 | 20 | 8.42 |
| boilerplate | B: post x high exposure | 0.264 | 1.228 | 0.844 | 1054 | 17 | 7.96 |
| boilerplate | A: AI share (pp) | -0.095 | 0.129 | 0.506 | 1240 | 20 | 8.42 |
| specificity | P: post | 0.232 | 0.449 | 0.627 | 1240 | 20 | 16.78 |
| specificity | B: post x high exposure | 0.075 | 0.821 | 0.938 | 1054 | 17 | 16.59 |
| specificity | A: AI share (pp) | -0.083 | 0.132 | 0.572 | 1240 | 20 | 16.78 |

Half-year chart: own_sim rises steadily from 2020 for all document types (ER 0.72 to 0.80); boilerplate creeps up from 2021 (ER 7.5% to 9.5%); peer_sim and specificity flat; 10-K series zigzag (December vs June/September year-ends). 10-K boilerplate 2019 (0.35) was a small-group artefact, now set missing (fewer than 10 documents per type-year).

Event study, calendar half-years (14 Dec 2026; SUPERSEDED: calendar 2022H2 counted as post although it is mostly pre-ChatGPT, intervals did not match the re-centred estimates; see referee review. Rerun with event-time bins pending.
 gaps high minus low AI exposure, relative to the pre-ChatGPT average, 95% firm-clustered intervals, 17 firms):
- peer_sim: pre gaps -0.2 to +0.4 (slight upward drift 2020H2-2021H2: -0.03, +0.15, +0.38); post rises steadily +0.50 (2022H2), +0.45, +0.45, +0.58, +0.72, +0.68, +0.88, +0.86, +1.19 (2026H2); several post intervals just exclude zero (2023H1, 2026H1). Top panel: high-exposure firms move from below to above their firm mean while low-exposure firms fall after 2025.
- own_sim: pre gaps -0.4, +1.7, +0.4, -0.3, -1.5 (2020H1-2022H1, falling); post -2.0 to -2.8 through 2025H2, then -4.0 and -5.2 (2026H2, interval excludes zero). Top panel: the gap comes from LOW-exposure firms continuing to raise year-on-year similarity (about -5 in 2020 to +3.6 in 2026) while high-exposure firms are flat after 2022; already converging before ChatGPT. Not evidence of AI rewriting.
- boilerplate, specificity: no pattern; boilerplate reference-period gap (2022H1) is an outlier (+1.1).
Reading: peer similarity is the only measure where high-exposure firms diverge after ChatGPT; with 17 firms and a mild 2021 drift it is suggestive only. Needs a formal pre-trend test (joint test of pre coefficients; trend-robust bounds) and Stage B power.

## 2026-12-14 · First analyst and market regressions (08_analyst_forecasts)

Earnings releases; firm and year-quarter FE; controls size, MTB, leverage, ROA, loss (+ log analysts before; + dispersion before; + volatility before); outcomes in percent; wild cluster bootstrap.

| Outcome | Spec | Coef | SE cl. | p_wild | N | Firms | Mean y |
|---|---|---|---|---|---|---|---|
| disp_post | A: AI share (pp) | 0.0007 | 0.0007 | 0.336 | 596 | 20 | 0.0405 |
| disp_post | B: post x high | -0.0066 | 0.0115 | 0.613 | 505 | 17 | 0.0439 |
| ferr_post | A | -0.0032 | 0.0034 | 0.338 | 587 | 20 | 0.2513 |
| ferr_post | B | -0.0390 | 0.1003 | 0.893 | 499 | 17 | 0.1743 |
| abs_rev | A | -0.0008 | 0.0008 | 0.310 | 594 | 20 | 0.0813 |
| abs_rev | B | -0.0323 | 0.0195 | 0.127 | 503 | 17 | 0.0840 |
| rev_share | A | -0.0313 | 0.2549 | 0.888 | 599 | 20 | 61.40 |
| rev_share | B | -0.7977 | 3.7974 | 0.835 | 508 | 17 | 61.33 |
| abs_car | A | -0.0443 | 0.0543 | 0.381 | 597 | 20 | 5.25 |
| abs_car | B | 0.8057 | 0.9006 | 0.359 | 507 | 17 | 5.30 |
| abvol | A | -0.0004 | 0.0053 | 0.936 | 601 | 20 | 0.62 |
| abvol | B | -0.0609 | 0.0718 | 0.396 | 510 | 17 | 0.63 |
| vol_post | A | -0.0066 | 0.0134 | 0.633 | 588 | 20 | 1.55 |
| vol_post | B | 0.1909 | 0.1281 | 0.169 | 499 | 17 | 1.51 |

## 2026-12-13/14 · WRDS data and panel (02_data_collection)

- Links: all 20 firms; INTU gvkey corrected 025180 to 027928; WMT and LIN confirmed NYSE on 30 Nov 2022.
- CRSP daily ends 31 Dec 2025 (annual update); Compustat daily used after; daily returns agree in the overlap (corr 1.0000 for every firm).
- Fama-French daily ends 30 Oct 2026.
- Panel coverage (10-K / 10-Q / ER): documents 147 / 473 / 620; controls ~97-100%; CAR 145 / 469 / 616; disp_post 103 / 350 / 607 (analysts revise at the ER, before the 10-Q/10-K is filed); abs_rev 102 / 364 / 600; AI exposure 126 / 401 / 527 (17 firms).

## 2026-12-14 · Babina et al. (2024) AI exposure (corrected INTU)

Pre-ChatGPT share of AI-skilled employees (%), 2019-2021 unless noted: NVDA 7.28, INTC 1.77, QCOM 1.68, META 1.64, ADBE 1.54, GOOGL 1.53, MSFT 1.51, INTU 1.28, AMZN 1.03, AAPL 0.67, TSLA 0.35, CSCO 0.32, CMCSA 0.29, TXN 0.29, AMGN 0.25, PEP 0.07, COST 0.01 (2018-2020, ~3% of employees counted). AVGO, AMD, HON missing (fewer than 5,000 counted employees). High exposure = above median of the 17.

## 2026-12-01 · AI score (04_ai_score, 05_score_validation, 06_adoption_descriptives)

- Estimator: Liang et al. (2024) distributional MLE, adjective vocabulary; human reference 8,387 pre-ChatGPT passages (60/20/20 split by document); AI reference 957 passages by Qwen2.5-14B-Instruct (notes then draft, prompt v4), 20% held out.
- Validation on held-out sentences, true alpha 0-50%: largest bias 0.9 pp; false positives about 0.5%; sd 0.4-1.4 pp at 1,000 sentences.
- AI-typical adjectives: impressive, notable, crucial, remarkable, nuanced, multifaceted, pivotal, robust. Human-typical: consolidated, general, residential, condensed, pursuant.
- Pre/post AI share (document-level bootstrap): all 0.81% to 1.15% (+0.34 pp, 95% CI -0.20 to 0.77, p 0.09); 10-K 0.75% to 1.98% (+1.23, p 0.075); 10-Q 0.78% to 0.74%; ER 0.91% to 1.32% (+0.41, CI -0.43 to 1.15, p 0.147). Document medians 0 for 10-Q and ER; 10-K median 0.20 to 1.05.
- Earnings releases and 10-Qs already rose in 2021H2-2022H1 (possible pre-trend).
- Open: polish-mode AI corpus (light editing), second generator (Gemini), other vocabularies, placebo dates.
