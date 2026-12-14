# Advisor and referee review, 14 December 2026

Produced by the `phd-advisor-referee` agent (`.claude/agents/phd-advisor-referee.md`) on
the repository at commit 9cb418b. Two key positioning claims were checked afterwards
against the source pages: Blankespoor, deHaan & Li (JAR 2026) and Redigolo & Marcarini
(SSRN 7201722) say what the review attributes to them. Other citations were checked by
the agent itself and should be read before being cited.

Status after the review: M6 (event-study timing, intervals, trend test) fixed in commit
8eb6003; everything else open.

---

## Part I: Referee report

### Summary of the contribution
The paper builds a Liang et al. word-frequency estimator of LLM-modified text, applies it to MD&A and earnings releases of the 20 largest Nasdaq firms (2019–2026), and asks whether ChatGPT made disclosure more alike across firms and less firm-specific (RQ2) and whether that changed analyst and market outcomes (RQ3), identified from the November 2022 release date interacted with a pre-period firm-level AI-talent measure (Babina et al. 2024). In Stage A the estimated AI share rises by about 0.3 pp and no homogenization or information-environment result survives pre-trend scrutiny.

### Major concerns

**M1. Positioning: the core claim is no longer available.** ROADMAP §1 states that "none of the papers above measure" homogenization. That is no longer true:
- [Blankespoor, deHaan & Li, "Generative AI in Financial Reporting", JAR 2026](https://www.gsb.stanford.edu/faculty-research/publications/generative-ai-financial-reporting): GAI use in earnings press releases, call prepared remarks, risk factors, MD&As and IPO filings through 2024; up to 4.5% of new text GAI-written in 2024. This is RQ1 on our document types, in a top journal.
- [Redigolo & Marcarini, SSRN 7201722](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7201722): ChatGPT as a quasi-experiment on 10-K risk factors, 2019–2024; AI text "more standardized, less specific"; weaker market reactions. RQ2 + RQ3 on another section.
- Huang et al., "The Penalty of AI-assisted Disclosure: Language Convergence…" (AOM 2026; [Binghamton summary](https://www.binghamton.edu/news/story/6493/will-ai-make-corporate-communication-the-same)): stylistic convergence in call prepared remarks, not in Q&A; negative initial market reaction.
- [Chen & Wang, SSRN 5959496](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5959496): opposite sign; AI text in call presentations (2015–2024) raises information density, tightens spreads, lowers analyst dispersion and error (IV).
- Also [Breuer & Siemer, SSRN 7729919](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7729919) and [Plate, Voshaar & Zimmermann, SSRN 5068116](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5068116).

"First to show homogenization" is not a viable claim. The open question is **why the evidence conflicts** (standardization and less information vs higher information density): the literature has not separated style convergence from content convergence, nor AI use from AI business exposure. The paper should be rebuilt around that question (M3, M4).

**M2. The DiD treatment measures being an AI producer, not exposure to AI drafting.** Babina et al. measure AI-skilled employees (AI investment and products). Above the median of 17 firms: NVDA, INTC, QCOM, META, ADBE, GOOGL, MSFT, INTU, which received the post-2022 AI fundamental shock (data-centre demand, AI product launches, AI talk). Spec B is confounded by business news. Eisfeldt, Schubert & Zhang ([NBER w31222](https://www.nber.org/papers/w31222)) separate workforce exposure to generative AI from product exposure; ours is the product side. The data say so: within firm, AI share is negatively related to peer_sim (A: −0.21, p 0.06) while post × high is positive (+0.66). A reduced form of the opposite sign to the outcome–treatment relation cannot run through AI drafting. And the "first stage" is 0.3–1.2 pp of AI share: even full homogenization of that text cannot move document-level TF-IDF cosine by 0.7–1.2 pp. Fix: a drafting-relevant exposure (occupational/task exposure of the workforce, IR/legal team characteristics); control for AI-topic intensity; show robustness to dropping semiconductors and software (impossible in Stage A, which says this cannot be tested here).

**M3. Similarity mixes topic and style.** TF-IDF cosine on content words mostly measures shared topics. When high-exposure firms all start discussing "AI", "data center", "inference", peer_sim rises with no LLM involved. Fix: a dyadic panel (pair-quarter similarity, pair and time fixed effects) with similarity decomposed into content (nouns, named entities, AI-topic lexicon removed) and style (function words, adjective/adverb profile, sentence length and syntax). Test whether high–high pairs converge differently from high–low and low–low. AI drafting predicts style convergence across pairs in proportion to joint AI use; the AI boom predicts content convergence among high–high pairs. This single design decides between the hypotheses and answers M1.

**M4. The AI score may pick up tone and news.** AI-typical adjectives (impressive, notable, crucial, remarkable, pivotal, robust) are also good-news words in an earnings release. A blow-out quarter (NVDA 2023–24) scores as "more AI" without any AI. This links mechanically to |CAR|, revisions and volatility in `01_first_regressions.py`, which has no earnings-surprise control. Fix: |SUE| (I/B/E/S actual minus pre-release consensus) and Loughran–McDonald tone as controls in every RQ3 regression; re-estimate the score without tone-bearing adjectives; show AI share does not predict SUE pre-period.

**M5. The measure is not validated where it matters.** PROGRESS W50 says "AI score validated"; only in-distribution synthetic recovery was done (held-out text from the same Qwen2.5-14B and v4 prompt). The 05 README tasks (fake-date placebo, hand labels, detector comparison, polish-mode corpus) are open. The DRAFT prompt asks for "polished, fluent… well-connected prose in your own style", pushing toward flowery adjectives; a legal/IR team letting Copilot tidy a paragraph produces much lighter edits, so the estimator understates real use. One open-source generator is not what firms use. No post-2022 known-human text checks false-positive drift; the false-positive rate (about 0.5%) is the same order as the effect (+0.34 pp). Blankespoor et al. measure the share of new text; our documents are heavily recycled, and recycled pre-2022 text cannot be AI-written. **Scoring only sentences absent from the firm's earlier filings should raise the signal several-fold at zero cost.**

**M6. Timing errors in the event study (confirmed; fixed in 8eb6003).** (a) Post was defined as calendar 2022H2 onwards, almost all pre-ChatGPT filings; the logged peer_sim "+0.50 (2022H2)" is a pre-treatment gap, which with the 2020H2–2021H2 drift is a pre-trend. (b) Re-centred coefficients carried intervals for the original contrast. (c) The trend-robust DiD fitted the trend on all periods, absorbing a growing post effect. (d) Pre-trend F and trend-robust numbers were not logged.

**M7. Other explanations for pre/post changes.** own_sim and boilerplate rise from 2020: COVID (2020 vs 2019, 2021 vs 2020), the SEC MD&A amendments (mandatory for fiscal years ending on or after August 2021; check the exact date), the 2022 rate shock. The 07 README still read own_sim as "the homogenization pattern" (fixed in 8eb6003).

**M8. Inference, multiple testing, power.** About 40 tests so far; two at p < 0.05, both pre/post without time controls and both pre-trend-driven: about what chance gives. With 8 of 17 firms treated, the wild cluster bootstrap is fragile (MacKinnon and Webb on few treated clusters). Use randomization inference over the 24,310 ways to assign 8 of 17 firms to "high". Pre-register a small family of primary outcomes (style similarity, specificity, dispersion, |CAR| given SUE) with Romano–Wolf adjusted p-values. Stage A has no power at the effect sizes a 1 pp AI share can produce: say so, and do not frame nulls as findings.

**M9. External validity and selection.** Mega-caps have heavy legal/IR review; some restricted staff use of ChatGPT in 2023 (reviewer's recollection, unchecked). Their AI share is the lowest one should expect. Liang et al. ([arXiv 2502.09747](https://arxiv.org/abs/2502.09747)) report up to 24% LLM-attributable text in corporate press releases; their job-posting results show more use by smaller and younger firms (a size split for press releases was not verified). The variation is in the cross-section of smaller firms.

### Minor concerns
1. 04 README stale vs code and log: "Prompt version v2" vs v4; Qwen2.5-7B vs 14B; "600 per type, 1,800" vs 957; boilerplate "excluded later from scoring" while `04_score_documents.py` scores every sentence including safe-harbour and recurring text.
2. Spec A in 07 and 08 uses all documents, including in-sample pre-period `human_ref` and `ai_source` documents whose alpha is biased toward zero. Restrict to out-of-sample or add a dummy.
3. Document-level alpha is mostly zero and noisy for short releases; validation covers only 200 and 1,000 sentences. Report recovery at release length; aggregate to firm-half-year.
4. `08_build_panel.py`: docstring says trading days, code uses calendar days; `rev_share` counts reiterations as revisions; day 0 excluded though I/B/E/S often stamps revisions on day 0.
5. 10-Q/10-K market windows overlap the earnings release when filed together (e.g. MSFT). Restrict RQ3 market tests to releases or control for same-day releases.
6. ferr_post mean 0.25 (Spec A) vs 0.17 (Spec B): the three firms without exposure (AVGO, AMD, HON) drive the tail; check outliers.
7. Boilerplate threshold counts 30–75% of documents, not firms; with several same-type documents per firm-year they differ. Use firms.
8. Peer sets change across quarters for non-calendar year-ends; the dyadic design removes this.
9. Housekeeping: output CSVs called "committed" are not in the repository; folder checklists stale (05, 07, 08); ROADMAP §1 positioning out of date.

### Recommendation
Stage A as it stands is not publishable and should not be written up as results: it is a successful pipeline pilot with null or pre-trend-driven estimates. A measurement section becomes publishable only after M5, and even then is incremental to Blankespoor et al. The full project, if M1–M4 are met (broad sample, dyadic style-vs-content decomposition, drafting-relevant exposure, resolving the Chen–Wang vs Redigolo–Marcarini conflict), is a credible RAST or CAR paper and a plausible TAR submission. A top-3 journal needs sharper variation than the ChatGPT date (prepared remarks vs Q&A, or firm-level adoption shocks). The BIST paper is a solid field-journal paper and the most clearly unclaimed piece.

---

## Part II: Advisor notes

### What is working
The pipeline (reproducible, 100% extraction, tests, document-level role splits, scale-up needs only a new firm list). The candour of the results log. The estimator code (`wordfreq.py`) correctly implements Liang et al. Few-cluster awareness and `common/inference.py`. The pre-treatment size ranking.

### Next steps, ranked
1. **Fix event-study timing and intervals, log the pre-trend F and trend-robust DiD.** About two hours; may remove the only suggestive result. If the peer_sim gap is already there in Jul–Nov 2022, drop the Babina DiD as a headline design. *(Code fixed 8eb6003; rerun pending.)*
2. **Positioning memo** against Blankespoor et al., Redigolo & Marcarini, Huang et al., Chen & Wang: two pages. New question: does AI convergence work through style or content, and is that why the informativeness evidence conflicts?
3. **Upgrade the measure on Stage A** (cheap, local): new-sentence-only scoring; polish-mode corpus and a second generator (Gemini free tier); a no-tone-adjectives variant; placebo dates (30 Nov 2020, 2021); post-2022 known-human text. If new-text AI share in releases stays below about 2% after 2023, document-level RQ3 is under-powered even at S&P 500 scale; switch to firm-level adoption.
4. **Stage B now:** earnings releases and 10-K MD&A for the S&P 500 (cheapest, best identified, clean SUE control). Scale-up starts in January, not M7.
5. **Dyadic style-vs-content similarity panel** with randomization inference: the hypothesis-deciding step.
6. **Replace Babina as the main exposure** with occupation-task exposure (Eisfeldt et al., or Eloundou-type exposure × firm occupation mix); keep Babina as an AI-product control; add AI-topic intensity. If results hold only with Babina, they are AI-boom effects.
7. **Transcripts on WRDS** (Capital IQ): prepared remarks vs Q&A for the same firm-quarter is the best within-firm control and the route to a higher tier. Do not pay for it.

### Stop or drop
Stop RQ3 regressions on the 20 firms. Drop own_sim as a homogenization outcome. Drop high-vs-low Babina exposure as the identifying contrast. Stop calling the score "validated" until the 05 tasks are done. Stop working on 10-Q MD&A (least likely AI-drafted, flat AI share, market windows overlap the release). Keep BIST, but after the Stage B measurement is fixed.

### For the next meeting with the formal advisor
1. A JAR 2026 paper (Blankespoor, deHaan & Li) and several 2025–26 SSRN papers now measure AI in our document types, one finding standardization in risk factors; the claim to be first on homogenization is gone. Propose re-positioning on style vs content convergence and the conflicting informativeness results (bring the memo).
2. Stage A is complete as a pilot; the pipeline works; the 20-firm results are null or pre-trend-driven and the AI-exposure DiD is confounded with the AI boom; they will not be reported as findings.
3. WRDS works; start Stage B in January (releases and 10-K MD&A, S&P 500) after a three-to-four-week measurement fix.
4. Ask for agreement on pre-specified primary outcomes, whether the university licenses earnings-call transcripts, and permission to drop the M7 scale-up date.

### Literature the agent checked (9–14 Dec 2026)
Blankespoor, deHaan & Li (JAR 2026); Redigolo & Marcarini (SSRN 7201722); Chen & Wang (SSRN 5959496); Huang et al. (AOM 2026, Binghamton summary only); Breuer & Siemer (SSRN 7729919); Plate, Voshaar & Zimmermann (SSRN 5068116); Liang et al. (arXiv 2502.09747); Eisfeldt, Schubert & Zhang (NBER w31222). Not checked: Heyvaert, Stouthuysen & Verdonck (SSRN 5911837); Doshi & Hauser (Science Advances).
