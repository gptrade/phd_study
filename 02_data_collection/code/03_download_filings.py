"""Step 3: download each document in data/interim/filings.csv.

    python 02_data_collection/code/03_download_filings.py

10-K / 10-Q: the primary document (HTML), not the full submission, which
  carries XBRL and exhibits and is many times larger.
ER: the 8-K's full submission file (.txt). Every document in it carries its
  official SEC type (<TYPE>EX-99.1), so the extractor picks the press
  release by type, not by file name (names vary: Nvidia uses q4fy24pr.htm,
  Amgen puts restated tables in amgn-ex992_*.htm). 8-K submissions are small.

Files: data/raw/edgar/docs/<cik>/<accession>_<doc_type>.htm (10-K, 10-Q)
       data/raw/edgar/docs/<cik>/<accession>_ER.txt          (releases)
Restartable: existing files are skipped. Failures: data/interim/download_log.csv
"""
import re
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from common.config import INTERIM, RAW  # noqa: E402
from edgar import ARCHIVES, filing_folder, get  # noqa: E402

DOCS = RAW / "edgar" / "docs"
_EX991 = re.compile(r"ex[-_]?99[-_.]?0?1(?!\d)|ex991|exhibit[-_]?99[-_.]?1(?!\d)", re.I)
_EX99 = re.compile(r"ex[-_]?99|exhibit[-_]?99", re.I)


def exhibit_991(names: list[str]) -> str | None:
    """Pick the press-release exhibit from a filing's file names."""
    docs = [n for n in names if n.lower().endswith((".htm", ".html", ".txt"))
            and not n.lower().endswith("-index.htm")]
    for pattern in (_EX991, _EX99):
        hits = sorted(n for n in docs if pattern.search(n))
        if hits:
            return hits[0]
    return None


def doc_url(r) -> str:
    if r.doc_type in ("10-K", "10-Q"):
        return filing_folder(r.cik, r.accession) + r.primary_document
    return f"{ARCHIVES}edgar/data/{r.cik}/{r.accession}.txt"


def doc_path(r) -> Path:
    ext = "txt" if r.doc_type == "ER" else "htm"
    return DOCS / str(r.cik) / f"{r.accession}_{r.doc_type}.{ext}"


def main():
    df = pd.read_csv(INTERIM / "filings.csv")
    log = []
    for i, r in enumerate(df.itertuples(), 1):
        dest = doc_path(r)
        if dest.exists():
            continue
        try:
            url = doc_url(r)
            data = get(url)
        except Exception as e:
            log.append({"accession": r.accession, "doc_type": r.doc_type, "error": str(e)})
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        if i % 50 == 0:
            print(f"{i}/{len(df)}")
    pd.DataFrame(log, columns=["accession", "doc_type", "error"]).to_csv(
        INTERIM / "download_log.csv", index=False)
    print(f"Done: {len(df) - len(log)} ok, {len(log)} failed (see download_log.csv)")
    if log:
        failed = pd.DataFrame(log).merge(df[["accession", "ticker"]], on="accession")
        print("\nFailures by firm and document type:")
        print(failed.groupby(["ticker", "doc_type"]).size().to_string())
        print("\nMost common errors:")
        print(failed.error.str[:90].value_counts().head(5).to_string())


if __name__ == "__main__":
    main()
