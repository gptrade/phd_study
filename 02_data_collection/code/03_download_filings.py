"""Step 3: download each document in data/interim/filings.csv.

    python 02_data_collection/code/03_download_filings.py

10-K / 10-Q: the primary document (HTML), not the full submission, which
  carries XBRL and exhibits and is many times larger.
ER: the 8-K's Exhibit 99.1 (the press release itself), found via the
  filing's index.json.

Files: data/raw/edgar/docs/<cik>/<accession>_<doc_type>.htm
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
from edgar import filing_folder, get, get_json  # noqa: E402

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
    folder = filing_folder(r.cik, r.accession)
    if r.doc_type in ("10-K", "10-Q"):
        return folder + r.primary_document
    index = get_json(folder + "index.json")
    name = exhibit_991([i["name"] for i in index["directory"]["item"]])
    if name is None:
        raise FileNotFoundError("no Exhibit 99 in filing")
    return folder + name


def main():
    df = pd.read_csv(INTERIM / "filings.csv")
    log = []
    for i, r in enumerate(df.itertuples(), 1):
        dest = DOCS / str(r.cik) / f"{r.accession}_{r.doc_type}.htm"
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


if __name__ == "__main__":
    main()
