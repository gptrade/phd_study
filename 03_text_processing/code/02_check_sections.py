"""Step 5: check where each extracted section starts and ends.

    python 03_text_processing/code/02_check_sections.py

Prints every document that is not "ok", with the start of its text, and
writes 03_text_processing/output/section_check.csv: for every document the
first and last 150 characters of the extracted section. Open the CSV in
PyCharm and scan the start/end columns: a 10-K section should start with
"Item 7. Management's Discussion..." and end just before Item 7A or Item 8.
"""
import re
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from common.config import PROCESSED  # noqa: E402

OUT = HERE.parent / "output"


def snippet(text: str, n: int = 150, end: bool = False) -> str:
    s = re.sub(r"\s+", " ", text or "")
    return s[-n:] if end else s[:n]


def main():
    df = pd.read_parquet(PROCESSED / "text_docs.parquet")
    df["start"] = df.text.map(snippet)
    df["end"] = df.text.map(lambda t: snippet(t, end=True))
    cols = ["ticker", "doc_type", "period_end", "status", "n_words_section", "start", "end"]
    OUT.mkdir(exist_ok=True)
    df.sort_values(["ticker", "doc_type", "period_end"])[cols].to_csv(OUT / "section_check.csv", index=False)

    if "method" in df:
        chap = df[df.method == "chapter"]
        if len(chap):
            print("Found by chapter title (cross-reference-index filers):",
                  ", ".join(sorted(chap.ticker.unique())), "\n")
    print(df.groupby("doc_type").n_words_section.describe(percentiles=[.1, .5, .9]).round(0).to_string())
    bad = df[df.status != "ok"].sort_values(["ticker", "doc_type", "period_end"])
    print(f"\n{len(bad)} document(s) not ok:")
    for r in bad.itertuples():
        print(f"  {r.ticker:6s} {r.doc_type:4s} {r.period_end}  {r.status:12s} {r.n_words_section:6,d} words | {r.start[:90]}")
    print(f"\nAll start/end snippets: {OUT / 'section_check.csv'}")


if __name__ == "__main__":
    main()
