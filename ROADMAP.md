# PhD Roadmap — The Homogenization of Disclosure

**Generative AI, Information Asymmetry and Market Efficiency**
Huseyin Gursah Pektas · Ozyegin University · Plan start: December 2026 (Month 1)

This roadmap turns the one-page proposal into phases, analyses and checkpoints. Each analysis has its own folder (`01_…` to `13_…`). Each folder's README gives the goal, inputs, outputs, method, a task checklist and a "done when" test.

---

## 1. Positioning: read this first

Since the proposal was written, several close papers have appeared. The descriptive question "are firms using AI to write disclosures?" is **no longer new on its own**:

| Paper | What it does | What is left for us |
|---|---|---|
| Liang et al. (2025, *Patterns*) | Distributional estimator: up to ~24% of corporate **press releases** LLM-assisted by late 2024 | Not 10-Ks, no market outcomes |
| Irons (2024, SSRN 4931744) | Commercial AI detectors on disclosures; investor response to **sentiment** | Detector-based, no homogenization, no analysts |
| Plate, Voshaar & Zimmermann (2024, SSRN 5068116) | GenAI use in **MD&A** and investor reactions, filing years 2021–2023 | Short window, no causal design, no peer similarity |
| FRL paper on Russell 1000 10-Ks (FinBERT-based detector) | AI-generated content and disclosure tone, which firms adopt | Large caps only, tone not information content |

**Our contribution has to be:**
1. **Homogenization** (RQ2): does AI make disclosure more alike across firms and less firm-specific? None of the papers above measure this.
2. **Information-environment consequences** (RQ3): analyst accuracy and dispersion, idiosyncratic volatility, bid-ask spreads. This is the information-asymmetry channel, not just the stock-price reaction.
3. **Credible identification**: exposure-based DiD, an event study and placebos, rather than correlations.
4. **Emerging-market evidence** (BIST/KAP, Turkish-language text). Nobody has this.

RQ1 (how much adoption) stays in the thesis, but as **measurement and a first stage**, not as a headline result.

**Action (Phase 0):** a full literature scan (SSRN, arXiv, NBER, top-3 finance and top accounting journals, 2023–2026) before data work starts. Record every close paper in `01_literature_review/close_papers.md`.

---

## 1b. Sample and period (revised 28 November 2026)

| | Choice |
|---|---|
| **Firms** | The **20 largest Nasdaq-listed US companies**, ranked by public float (market value held by non-insiders, from the 10-K cover page) on or before **30 Nov 2022**, ChatGPT's release date |
| **Period** | **Fiscal 2019 to the end of Q3 2026**: about 15 quarters before ChatGPT and 15 after |
| **Documents** | 10-K MD&A (annual), 10-Q MD&A (quarterly), earnings press releases (8-K Item 2.02, Exhibit 99.1) |
| **Panel size** | ~20 firms × ~31 quarters ≈ 600 firm-quarters; ~1,200 documents in all |
| **Source** | SEC EDGAR only (no licence needed); the selection is reproducible with `02_data_collection/code/01_select_sample.py` |

**Why rank on 2022 size?** Ranking on today's size would select firms because of what happened after ChatGPT (e.g. the AI-chip rally). Pre-treatment ranking avoids that.

**Who is excluded:** foreign issuers listed on Nasdaq (e.g. ASML, AstraZeneca) file 20-F/6-K, not 10-K/10-Q, so they have no comparable MD&A or quarterly releases.

**Known limits of a 20-firm sample, and how the plan handles them:**
- **Little cross-sectional variation.** The largest Nasdaq firms are mostly tech, all highly exposed to AI. A between-firm DiD (high vs. low exposure) has almost no control group. With 20 firms the main design becomes **within-firm over time**: event study around Nov 2022, comparing each firm with itself, and comparing documents of the same firm that AI can and cannot draft (earnings releases vs. earnings-call Q&A).
- **Few clusters.** Standard errors clustered by 20 firms are unreliable; use wild-cluster bootstrap and report firm-by-firm results.
- **External validity.** Mega-caps have large legal and IR teams, so their adoption may differ from smaller firms'.
- **Therefore two stages:** **Stage A** (this sample) builds and validates every measure and gives the first descriptive and within-firm results. **Stage B** (from M7) scales the same code to the Nasdaq-100 / S&P 500 and then the full CRSP–Compustat universe for the causal tests of Paper 1. The code is written so that only the firm list changes.

---

## 2. Phases and timeline

| Phase | Months | Calendar | Folders | Main output |
|---|---|---|---|---|
| **0. Set-up and positioning** | M1 | Dec 2026 | 01 | Literature map, novelty memo, data-access confirmed, supervisor sign-off |
| **1. Data pipeline (Stage A: 20 firms)** | M1–M2 | Dec 2026 – Jan 2027 | 02, 03 | 10-K, 10-Q and earnings-release text, FY2019 – Q3 2026 |
| **2. AI-use score** | M2–M5 | Jan – Apr 2027 | 04, 05 | Validated firm-quarter AI score (the thesis's core measure) |
| **3. Adoption facts and first results (Stage A)** | M4–M6 | Mar – May 2027 | 06, 07 | Adoption over time, homogenization within the 20 firms |
| **4. Scale-up and main tests (Stage B)** | M6–M10 | May – Sep 2027 | 02–10 | Same pipeline on S&P 500 / full universe; analyst and market results, causal design |
| **5. Robustness and Paper 1** | M10–M12 | Sep – Nov 2027 | 11, 13 | Paper 1 draft, first conference submission |
| **6. Paper 2: mechanisms** | M13–M18 | Dec 2027 – May 2028 | 07–10, 13 | Who gains or loses: complexity, analyst type, investor base |
| **7. Paper 3: BIST extension** | M15–M24 | Feb – Nov 2028 | 12, 13 | Turkish-language AI score, BIST results |
| **8. Thesis assembly** | M22–M24 | Sep – Nov 2028 | 13 | Full thesis manuscript, defense preparation |

```
               M1  M3  M6  M9  M12 M15 M18 M21 M24
0 Set-up       ██
1 Data         ██████
2 AI score         ███████
3 RQ1                  █████
4 RQ2/RQ3                ██████████
5 Paper 1                         █████
6 Paper 2                              ██████████
7 Paper 3 BIST                             ████████████████
8 Thesis                                            ██████
```

---

## 3. Analyses (one folder each)

| Folder | Analysis | Research question |
|---|---|---|
| `01_literature_review` | Literature map, close papers, hypotheses development | All |
| `02_data_collection` | EDGAR 10-K and 8-K (Ex. 99.1) download; WRDS pulls; identifier links | All |
| `03_text_processing` | MD&A extraction, cleaning, sectioning, tokenization | All |
| `04_ai_score` | Distributional AI-use estimator (Liang et al.), firm-quarter score | RQ1 |
| `05_score_validation` | Hand-labelled sample, synthetic tests, detector comparison | RQ1 |
| `06_adoption_descriptives` | Diffusion over time, determinants of adoption | RQ1 |
| `07_homogenization` | Peer similarity, stickiness, specificity, boilerplate | RQ2 |
| `08_analyst_forecasts` | Forecast error, dispersion, revisions | RQ3 |
| `09_market_reaction` | Idiosyncratic volatility, abnormal volume, spreads, ERC | RQ3 |
| `10_identification` | DiD, event study, exposure instrument, placebo tests | RQ2, RQ3 |
| `11_robustness` | Alternative scores, samples, windows, clustering | All |
| `12_bist_extension` | KAP disclosures, Turkish AI score, BIST outcomes | Paper 3 |
| `13_papers` | Paper drafts, slides, thesis chapters | — |

Shared code lives in `common/`. **Data is never committed** (WRDS licence terms, file size); see `data/README.md`.

---

## 4. Design decisions to settle early

These came up when turning the proposal into a plan. Each one changes the code, so decide them with your supervisor in Phase 0.

1. **The treatment variable.** The AI score is ~0 for everyone before Nov 2022 by construction, so `AIScore × Post` is really the post-period score itself, and that score is chosen by the firm (endogenous). Cleaner design:
   - **Reduced form:** `Exposure_i (pre-2022) × Post_t`, where exposure is fixed before ChatGPT.
   - **2SLS:** instrument the realized `AIScore_it` with `Exposure_i × Post_t`.
   - Report both, plus an **event study** (yearly leads and lags) to show no pre-trends.
2. **Exposure data.** Firm-level exposure from Eisfeldt, Schubert & Zhang (2023) may not be public. **Preferred source (added 30 Nov 2026): Babina, Fedyk, He & Hodson (2024, JFE)** firm-level AI-talent measures, public for 2010-2018 and available on request through 2024 with a generative-AI subcategory (see `01_literature_review/notes/babina_fedyk_he_hodson_2024.md`). Fallback: industry- or occupation-level generative-AI exposure (Felten, Raj & Seamans, language-modeling AIOE), which is public.
3. **Unit of the score.** Liang et al.'s estimator gives a share for a *group* of documents, not a probability for one document. Decide whether to apply it per firm-quarter or firm-year (long MD&As make this workable) or per firm-group, and test how precise it is (folder 05).
4. **Confounders in the post-period.**
   - The 2022–23 rate shock and the 2023 banking stress hit sectors unevenly. Use industry × year fixed effects.
   - The **SEC's 2020 MD&A amendments** (Reg S-K Items 301/302/303) changed MD&A content from fiscal 2021. The pre-period must not mix pre- and post-amendment filings without a control. One option is to start the main sample in FY2021.
5. **Sample window.** Fiscal 2019 to Q3 2026 (§1b). FY2022 10-Ks are filed in early 2023, so they are the first possibly treated annual filings; 10-Qs and earnings releases are treated from the quarter ending Dec 2022. Several sample firms have non-calendar fiscal years (e.g. Apple ends in September, Microsoft in June), so "post" is defined by **filing date** after 30 Nov 2022, not by fiscal year.
6. **Data access.** Confirm WRDS access (Compustat, CRSP, I/B/E/S, CCM linking) through Ozyegin. Earnings-call transcripts (for the placebo) need Capital IQ or Refinitiv. Check which one the university licenses.

---

## 5. Milestones and checkpoints

| When | Checkpoint | Pass test |
|---|---|---|
| End M1 | Novelty memo approved | Supervisor agrees on contribution vs. close papers |
| End M2 | Stage A corpus built | ≥ 95% of the 20 firms' 10-K, 10-Q and release documents parsed |
| End M5 | AI score validated | Estimator recovers known AI shares in synthetic tests within ± 5 pp; clear jump after Nov 2022 and none at fake dates |
| End M6 | Stage A results | Adoption and homogenization figures for the 20 firms; go/no-go on scale-up |
| End M9 | First main results | Event-study plots, main DiD tables for RQ2 and RQ3 |
| End M12 | Paper 1 submitted | To a conference (e.g. FMA, EFA, AFA PhD poster) and SSRN |
| End M18 | Paper 2 draft | Mechanisms and heterogeneity done |
| End M24 | Thesis draft | Three papers plus introduction and conclusion |

---

## 6. Next four weeks (December 2026)

- [ ] Literature scan, fill `01_literature_review/close_papers.md`
- [ ] Write the 2-page novelty memo and agree it with the supervisor
- [ ] Confirm WRDS access, and which transcript database is licensed
- [ ] Email Eisfeldt, Schubert & Zhang about firm-level exposure data
- [ ] Set up the Python environment (`requirements.txt`) and SEC EDGAR user-agent
- [x] Run the Stage A pipeline (`02_data_collection/README.md`): 20 firms, 1,240 documents, 100% parsed (30 Nov 2026)

---

## 7. Working rules

- One folder per analysis. Code in `code/`, results in `output/`, notes in the README.
- Scripts are numbered in run order (`01_download.py`, `02_parse.py`…).
- Every table and figure in a paper must be produced by a script in this repo.
- Random seeds fixed, package versions pinned, raw data read-only.
- Weekly progress line in `PROGRESS.md`.
