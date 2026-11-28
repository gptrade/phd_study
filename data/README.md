# data/

Local only; everything below this folder except this README is ignored by git.

| Folder | Contents | Rule |
|---|---|---|
| `raw/` | Files exactly as downloaded (EDGAR, WRDS extracts, KAP) | Read-only once downloaded |
| `interim/` | Link tables, partly cleaned files | Rebuilt by scripts |
| `processed/` | Analysis-ready panels and text | Rebuilt by scripts |

WRDS data (Compustat, CRSP, I/B/E/S) is licensed and must not be pushed to GitHub, even to a private repository.
