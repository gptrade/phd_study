# Progress log

One line per week: what was done, what is blocked, what is next.

| Week | Done | Blocked | Next |
|---|---|---|---|
| 2026-W48 | Repository and roadmap set up; sample changed to 20 largest Nasdaq firms, FY2019–Q3 2026; scripts for EDGAR download and MD&A extraction (tested on synthetic filings) | SEC not reachable from Claude's workspace: run pilot locally | Run Stage A, check 15 documents by hand, literature scan, WRDS access |
| 2026-W49 | Stage A corpus complete: 20 firms, FY2019–Q3 2026, 1,240 documents (147 10-K, 473 10-Q, 620 earnings releases); 100% extracted; median MD&A 7,763 words (10-K), 5,779 (10-Q); Intel/Honeywell via chapter titles | — | Hand-check section_check.csv; start 04_ai_score (reference corpora) |
