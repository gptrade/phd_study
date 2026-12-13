# 02 · Data collection and linking

**Research question:** All  ·  **Timing:** Stage A (M1–M2): 20 firms · Stage B (M6+): scale-up

## Goal
Build the raw inputs: filing text, then (Stage B) financial, market and analyst data, and the identifier links between them.

## Sample (Stage A)
The 20 largest Nasdaq-listed US filers by public float on or before 30 Nov 2022. Documents from fiscal 2019 to the end of Q3 2026: 10-K and 10-Q primary documents, and earnings releases (8-K Item 2.02, Exhibit 99.1). See ROADMAP §1b. Settings live in `common/config.py`.

## Inputs
- SEC EDGAR: `company_tickers_exchange.json` (listing exchange), each firm's `dei:EntityPublicFloat` history and `us-gaap:Assets` (companyconcept API, for size and its sanity check), company submissions API (filing lists), filing archives (documents).
- Stage B: WRDS (Compustat, CRSP, CCM link, I/B/E/S and its CRSP link); earnings-call transcripts (Capital IQ or Refinitiv); generative-AI exposure data.

## Outputs
- `data/interim/sample_firms.csv` (also committed as `output/sample_firms.csv`)
- `data/interim/filings.csv`: one row per document (doc_type 10-K / 10-Q / ER)
- `data/raw/edgar/docs/<cik>/<accession>_<doc_type>.htm` (never committed)
- `data/interim/download_log.csv`: any failures

## Run Stage A

Run from the repository root **on your own computer** (SEC blocks many cloud servers).

```bash
pip install -r requirements.txt
cp .env.example .env        # put your name and e-mail in SEC_USER_AGENT

python 02_data_collection/code/01_select_sample.py        # prints the 20 firms (first run 5-10 min)
python 02_data_collection/code/02_build_filing_list.py    # counts of 10-K / 10-Q / ER per firm
python 02_data_collection/code/03_download_filings.py     # ~1,200 documents, roughly 10 minutes
python 03_text_processing/code/01_extract_text.py         # extraction quality report (5-10 min)
python 03_text_processing/code/02_check_sections.py       # where each section starts and ends
python 03_text_processing/code/03_list_headings.py        # heading lines of documents not ok (diagnostic)

python -m pytest 02_data_collection/code 03_text_processing/code   # offline tests
```

Expected per firm: 7–8 10-Ks, 23–24 10-Qs, and one earnings release per 10-K/10-Q. Releases are matched to periods (the last Item 2.02 8-K between the period end and the 10-Q/10-K filing), because some Item 2.02 8-Ks are not results releases: Tesla also files quarterly delivery numbers this way. Item 2.02 8-Ks not used are listed in `data/interim/er_unmatched.csv`. A line ending in `<- N period(s) without a release` needs a look.

## Run the WRDS pulls (20 firms)

Needs `WRDS_USERNAME=<your WRDS username>` in `.env`. The first connection asks for your WRDS password and offers to save it in `~/.pgpass` (answer `y`); approve the Duo push on your phone.

```bash
python 02_data_collection/code/06_wrds_links.py        # gvkey, PERMNO, I/B/E/S ticker, exchange on 30 Nov 2022 (1 min)
python 02_data_collection/code/07_wrds_download.py     # Compustat, CRSP daily, Fama-French, I/B/E/S (5-10 min)
python -m pytest 02_data_collection/code/test_wrds.py  # offline tests
```

| Step | Output (licensed, never committed) | Committed check |
|---|---|---|
| 06 | `data/interim/wrds_links.parquet`: ticker, CIK, gvkey, PERMNO, I/B/E/S ticker, exchange | `output/wrds_link_check.csv` (yes/no flags) |
| 07 | `data/raw/wrds/comp_funda, comp_fundq, crsp_daily, comp_secd, ff_daily, ibes_summary, ibes_detail, ibes_actuals .parquet` | `output/wrds_summary.csv` (rows, firms, date range) |

Coverage: January 2016 to December 2026, so lags and the pre-period exist before the FY2019 text sample. I/B/E/S forecasts: EPS, one and two fiscal years ahead (fpi 1, 2) and one and two quarters ahead (fpi 6, 7). CRSP: the current CIZ file `crsp.dsf_v2`, or the legacy `crsp.dsf` where the account still has only that. If WRDS has renamed a column, the script retries the table with all columns and notes it in the summary; a table the account cannot read is reported and skipped, not fatal. Step 06 also checks Walmart and Linde, which were excluded by hand as NYSE-listed.

**First run, 13 Dec 2026.** All 20 firms linked; Walmart and Linde confirmed NYSE on 30 Nov 2022. Intuit's hand-written gvkey (025180) was wrong; corrected to 027928 in `output/sample_gvkey.csv`, all others confirmed. CRSP daily in this subscription ends 31 Dec 2025 (annual update), so `comp_secd` (Compustat daily prices) covers 2026; the 2016–2025 overlap checks that the two agree.

## Build the analysis panel

```bash
python 02_data_collection/code/08_build_panel.py --vocab adj
python -m pytest 02_data_collection/code/test_panel.py   # offline tests
```

One row per scored document, with its AI share, Compustat controls (size, market-to-book, leverage, ROA, loss, R&D), Babina AI exposure, analyst measures for the next fiscal quarter around the filing date (number of analysts, dispersion, forecast error, revisions), and market measures (CAR [-1,+1], abnormal volume, return volatility before and after). Definitions are at the top of the script. Saved as `data/processed/panel_docs_<vocab>.parquet` (licensed, not committed); `output/panel_coverage_<vocab>.csv` and `output/returns_check.csv` are safe to commit.

## Method notes
- Size uses public float, each firm's latest value dated between June 2021 and 30 Nov 2022, read from the firm's own history so every fiscal calendar is covered.
- Sanity filter: some small filers tag the float in the wrong unit (values 1,000x too large). A value above $3.5 trillion, or above 50x the firm's total assets, is dropped; dropped firms are printed and saved in `output/sample_dropped.csv`. Float excludes insider holdings, so founder-controlled firms (e.g. Meta, Tesla) rank lower than on total market cap. Stage B can switch to CRSP market cap at the same date.
- The exchange comes from SEC's current ticker file, which shows today's listing. Firms that moved to Nasdaq after 30 Nov 2022 are excluded through `NOT_NASDAQ_AT_SIZE_DATE` in `common/config.py`: Walmart (NYSE until Dec 2025) and Linde (NYSE in 2022). Stage B replaces this list with CRSP exchange codes.
- Rate limit: 8 requests/second with a declared User-Agent (SEC fair-access rules). Everything is cached, so steps can be re-run.

## Tasks
- [x] EDGAR client, sample selection, filing list, downloader (tested offline)
- [ ] Run Stage A and commit `output/sample_firms.csv`
- [x] WRDS access confirmed (13 Dec 2026); WRDS link and download scripts written (06, 07, tested offline)
- [x] Run 06 and 07; replace hand-written gvkeys with confirmed ones (INTU corrected)
- [x] Re-run `05_babina_exposure.py` with the corrected Intuit gvkey (INTU 1.28%; 17 of 20 reliable)
- [ ] Build the document-level panel (`08_build_panel.py`)
- [ ] Transcript database
- [ ] Request firm-level exposure data; download Felten et al. AIOE as a fallback
- [ ] Stage B: full-index 10-K list for the universe, WRDS pulls, CIK–GVKEY–PERMNO–IBES links

## Done when
Stage A: every sample firm has its 10-Ks, 10-Qs and releases downloaded, with failures listed. Stage B: ≥ 90% of Compustat firm-years matched to a 10-K and a PERMNO.

## Layout
- `code/`
- `output/`
