"""Step 3: download the full submission file of each filing in a list.

    python 02_data_collection/code/03_download_filings.py --list data/interim/pilot_filings.csv

Files go to data/raw/edgar/10k/<cik>/<accession>.txt. Already-downloaded
files are skipped, so the script can be stopped and restarted.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common.config import RAW  # noqa: E402
from edgar import BASE, get  # noqa: E402


def main(list_path):
    df = pd.read_csv(list_path)
    out_dir = RAW / "edgar" / "10k"
    failed = []
    for i, r in enumerate(df.itertuples(), 1):
        dest = out_dir / str(r.cik) / f"{r.accession}.txt"
        if dest.exists():
            continue
        try:
            data = get(BASE + r.path)
        except Exception as e:
            failed.append((r.accession, str(e)))
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        if i % 25 == 0:
            print(f"{i}/{len(df)}")
    print(f"Done. {len(df) - len(failed)} ok, {len(failed)} failed.")
    for acc, err in failed:
        print("  FAILED", acc, err)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--list", required=True)
    main(p.parse_args().list)
