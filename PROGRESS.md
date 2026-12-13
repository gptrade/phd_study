# Progress log

One line per week: what was done, what is blocked, what is next.

| Week | Done | Blocked | Next |
|---|---|---|---|
| 2026-W48 | Repository and roadmap set up; sample changed to 20 largest Nasdaq firms, FY2019–Q3 2026; scripts for EDGAR download and MD&A extraction (tested on synthetic filings) | SEC not reachable from Claude's workspace: run pilot locally | Run Stage A, check 15 documents by hand, literature scan, WRDS access |
| 2026-W49 | Stage A corpus complete: 20 firms, FY2019–Q3 2026, 1,240 documents (147 10-K, 473 10-Q, 620 earnings releases); 100% extracted; median MD&A 7,763 words (10-K), 5,779 (10-Q); Intel/Honeywell via chapter titles | — | Hand-check section_check.csv; start 04_ai_score (reference corpora) |
| 2026-W50 | AI score validated (bias ≤ 0.9 pp); first pre/post (+0.34 pp, p = 0.09; 10-K MD&A +1.23 pp); interim report sent to advisor. WRDS access: gvkeys confirmed (INTU corrected to 027928), CRSP/Compustat/I/B/E/S pulled; CRSP ends 2025, Compustat daily covers 2026 (returns agree, corr 1.00). Document panel built (1,240 docs). First regressions on earnings releases (firm + quarter FE, wild cluster bootstrap): no outcome significant at 10% for AI share or post × high AI exposure; closest: smaller analyst revisions (−0.03 pp of price, p = 0.13) and higher post-release volatility (+0.19 pp, p = 0.17) for high-exposure firms | Power: with 17–20 firms the minimum detectable effect on |CAR| is about half its mean | Decide: Stage B scale-up vs RQ2 homogenization measures first |
