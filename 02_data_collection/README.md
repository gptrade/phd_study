# 02 · Data collection and linking

**Research question:** All  ·  **Timing:** Phase 1 (M1–M3)

## Goal
Build the raw inputs: filings text, financial and market data, analyst data, and the identifier links between them.

## Inputs
SEC EDGAR (10-K, 10-K405, 10-KSB; 8-K Item 2.02 Exhibit 99.1); WRDS: Compustat, CRSP, CCM link, I/B/E/S and its CRSP link; earnings-call transcripts (Capital IQ or Refinitiv); generative-AI exposure data.

## Outputs
`data/raw/` (never committed), and a firm-year key table `data/interim/links.parquet` with CIK, GVKEY, PERMNO, IBES ticker, fiscal year, filing date.

## Method
Download through the EDGAR full-index with a declared User-Agent and ≤10 requests/second. Check whether Loughran–McDonald's cleaned 10-X files (Notre Dame SRAF) cover 2019–2025; if so they save parsing time. Link CIK→GVKEY via Compustat, GVKEY→PERMNO via CCM, PERMNO→IBES via the WRDS link table.

## Tasks
- [ ] Confirm WRDS access and the transcript database
- [ ] Script: EDGAR index → 10-K list FY2019–2025
- [ ] Script: 8-K Item 2.02 → Exhibit 99.1 earnings releases
- [ ] WRDS pulls: Compustat annual, CRSP daily, I/B/E/S detail and summary
- [ ] Build and test the link table; log match rates by year
- [ ] Request firm-level exposure data; download Felten et al. AIOE as fallback

## Done when
≥ 90% of Compustat firm-years have a 10-K and a PERMNO; match rates documented.

## Layout
- `code/`
- `output/`
