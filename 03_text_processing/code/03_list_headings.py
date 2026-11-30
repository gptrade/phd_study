"""Diagnostic: list the heading lines of documents whose section was not found
correctly, so the extraction rules can be fixed from what the filings
actually contain.

    python 03_text_processing/code/03_list_headings.py

By default it takes, for every firm and document type (10-K, 10-Q) that has
documents not "ok", the most recent such document. It writes
03_text_processing/output/headings_check.txt: for each document, every short
line that looks like a heading (Part/Item lines, MD&A, market risk,
financial statements, risk factors, controls, cross-reference index), with
its character position and the word count to the next listed line.
"""
import re
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from common.config import INTERIM, PROCESSED, RAW  # noqa: E402
from mdna import PATTERNS, heading_positions, html_to_text  # noqa: E402

OUT = HERE.parent / "output"
DOCS = RAW / "edgar" / "docs"
KEYWORDS = re.compile(
    r"^\s*(part\s+[iv]+\b|item\s*\d|management.{0,3}s\s+discussion|quantitative\s+and\s+qualitative"
    r"|financial\s+statements|consolidated\s+statements|notes\s+to\s+(the\s+)?consolidated"
    r"|risk\s+factors|controls\s+and\s+procedures|form\s+10-[kq]\s+cross|cross.reference"
    r"|index\b|table\s+of\s+contents|our\s+business|results\s+of\s+operations|liquidity)",
    re.I)


def heading_lines(text: str) -> list[tuple[int, str]]:
    out, pos = [], 0
    for line in text.split("\n"):
        if line.strip() and len(line.split()) <= 40 and KEYWORDS.search(line):
            out.append((pos, line.strip()[:110]))
        pos += len(line) + 1
    return out


def main():
    docs = pd.read_parquet(PROCESSED / "text_docs.parquet")
    bad = docs[(docs.status != "ok") & docs.doc_type.isin(["10-K", "10-Q"])]
    picks = bad.sort_values("period_end").groupby(["ticker", "doc_type"]).tail(1)
    if picks.empty:
        print("All 10-K and 10-Q sections are ok; nothing to list.")
        return
    lines_out = []
    for r in picks.sort_values(["ticker", "doc_type"]).itertuples():
        f = DOCS / str(r.cik) / f"{r.accession}_{r.doc_type}.htm"
        text = html_to_text(f.read_text(encoding="utf-8", errors="ignore"))
        start_re, end_re = PATTERNS[r.doc_type]
        lines_out.append("=" * 100)
        lines_out.append(f"{r.ticker} {r.doc_type} period {r.period_end}  status={r.status}  "
                         f"section={r.n_words_section:,} words  document={len(text.split()):,} words  file={f.name}")
        lines_out.append(f"start headings at: {heading_positions(start_re, text)[:10]}")
        lines_out.append(f"end headings at:   {heading_positions(end_re, text)[:10]}")
        heads = heading_lines(text)
        for i, (pos, line) in enumerate(heads):
            nxt = heads[i + 1][0] if i + 1 < len(heads) else len(text)
            words = len(text[pos:nxt].split())
            lines_out.append(f"{pos:>9,}  {words:>6,}w  {line}")
    OUT.mkdir(exist_ok=True)
    path = OUT / "headings_check.txt"
    path.write_text("\n".join(lines_out), encoding="utf-8")
    print(f"Listed {len(picks)} document(s): {', '.join(picks.ticker + ' ' + picks.doc_type)}")
    print(f"Written to {path}  (attach this file in the chat)")


if __name__ == "__main__":
    main()
