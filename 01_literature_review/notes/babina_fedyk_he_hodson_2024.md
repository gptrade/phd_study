# Babina, Fedyk, He & Hodson (2024), "Artificial intelligence, firm growth, and product innovation", JFE 151, 103745

**Evaluated:** 30 Nov 2026 for the thesis measure (04_ai_score).

## What they measure
Firm-level AI *investment* via AI-skilled human capital (not AI-written text).
1. Skill AI-relatedness: w_s = share of job postings requiring skill s that also require a core AI skill (ML, NLP, CV, AI) or have one in the title (Burning Glass, ~15,000 skills). "Tensorflow" 0.9, "Microsoft Office" 0.003.
2. Job: mean w_s over the posting's skills; AI job if > 0.1 (threshold by manual inspection).
3. Firm: share of employees whose resume (Cognism) contains one of the 67 most AI-related terms (or AI patents/publications).
Sample 2010-2018, non-tech US public firms. Long differences 2010-18, distributed lead-lag, IV = 2010 share of STEM hires from AI-strong universities (pre-2010 publications).

## Fit with this thesis
- **Not a substitute for our score.** Different construct (AI talent vs AI-drafted disclosure), commercial data, pre-generative-AI period. Main score stays Liang et al. (distributional word-frequency estimator).
- **Use 1, exposure / first stage:** their firm-level AI measures 2010-2018 are public (Mendeley, doi 10.17632/s26kxvspn7). Updated panel through 2024 with a *generative AI* subcategory is available on request (form on taniababina.com/data.html). Pre-2022 AI-talent intensity = ex-ante exposure for DiD, heterogeneity and IV. Replaces the uncertain Eisfeldt et al. firm-level data.
- **Use 2, validation template for 05_score_validation:** rise over time; industry pattern; manual inspection of top-scored items; rank correlation between two independent constructions (theirs 0.27-0.57; ours: Qwen-based vs Gemini-based score).
- **Use 3, robustness version of the score:** passage-level classification + cutoff -> firm-quarter share of AI passages (their item -> threshold -> firm-share logic), alongside Liang's corpus-level alpha.
- Caveat: their sample excludes tech firms; our Stage A firms are mostly tech.

## Replication package (downloaded 30 Nov 2026, data/raw/babina2024, ~300 MB, local only)
- dataset_list.xlsx: Cognism and Burning Glass measures are **real** ("as per terms of use", provided); Compustat/CRSP files are **pseudo** (confidential, not provided): do not use them.
- `ai_firm_map_2021.dta`: gvkey x year 2005-2021, aiempl, totalempl (resume-based) -> our pre-ChatGPT exposure (02_data_collection/code/05_babina_exposure.py).
- `ai_firm_map.dta` (1990-2018, + AI-knowledge employees), `ai_firm_map_aitech.dta` (to 2020, AI software use), `bg_compustat_allai.dta` (job-posting measures 2007-2018), `uni_iv.dta` (their university instrument by gvkey).
- Identifier: gvkey only. Sample link written by hand in 02_data_collection/output/sample_gvkey.csv; confirm with WRDS CRSP/Compustat link.

## To do
- [ ] Request the 2024 firm-level measures (form on taniababina.com/data.html), as PhD student at Ozyegin
- [x] Download the Mendeley package (30 Nov 2026); [ ] check coverage of our 20 firms (run 05_babina_exposure.py)
- [ ] Add their validation steps to 05_score_validation/README.md
