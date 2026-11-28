# phd_study

PhD thesis research: **The Homogenization of Disclosure: Generative AI, Information Asymmetry and Market Efficiency**
Huseyin Gursah Pektas · PhD in Business Administration (Finance), Ozyegin University

- **Plan and timeline:** [`ROADMAP.md`](ROADMAP.md)
- **Weekly progress:** [`PROGRESS.md`](PROGRESS.md)
- **Proposal:** [`docs/`](docs/)

## Repository layout

| Folder | Analysis |
|---|---|
| `01_literature_review` | Literature map, close papers, novelty memo |
| `02_data_collection` | EDGAR, WRDS, identifier links |
| `03_text_processing` | MD&A and earnings-release cleaning |
| `04_ai_score` | Distributional AI-use estimator |
| `05_score_validation` | Synthetic, placebo and hand-label validation |
| `06_adoption_descriptives` | RQ1: adoption facts |
| `07_homogenization` | RQ2: similarity, specificity, boilerplate |
| `08_analyst_forecasts` | RQ3: forecast error and dispersion |
| `09_market_reaction` | RQ3: volatility, spreads, volume, ERC |
| `10_identification` | DiD, event study, IV, placebos |
| `11_robustness` | Referee-proofing |
| `12_bist_extension` | Paper 3: BIST / KAP |
| `13_papers` | Drafts, slides, thesis |
| `common/` | Shared Python code (paths, config) |
| `data/` | Local data, **not committed** |

## Set-up

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add your SEC user-agent and WRDS username
```
