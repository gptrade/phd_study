# data/

Local only; everything below this folder except this README is ignored by git.

| Folder | Contents | Rule |
|---|---|---|
| `raw/` | Files exactly as downloaded (EDGAR, WRDS extracts, KAP) | Read-only once downloaded |
| `interim/` | Link tables, partly cleaned files | Rebuilt by scripts |
| `processed/` | Analysis-ready panels and text | Rebuilt by scripts |

WRDS data (Compustat, CRSP, I/B/E/S) is licensed and must not be pushed to GitHub, even to a private repository.

## External datasets (also local only)

| Folder | Source | Use |
|---|---|---|
| `raw/babina2024/` | Babina, Fedyk, He & Hodson (2024, JFE) replication package, Mendeley doi 10.17632/s26kxvspn7 (unzipped as downloaded, ~300 MB) | Firm-level AI-talent measures 2010-2018: pre-ChatGPT AI exposure. Contains pseudo-Compustat data: never commit. |
