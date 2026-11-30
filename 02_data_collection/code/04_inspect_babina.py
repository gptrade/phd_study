"""Inspect the Babina, Fedyk, He & Hodson (2024, JFE) replication package.

    python 02_data_collection/code/04_inspect_babina.py

Reads data/raw/babina2024 (unzipped as downloaded) and writes a report to
data/interim/babina_inspection.txt (local only; attach it in the chat):
  1. the package readme (RTF converted to plain text)
  2. dataset_list.xlsx (which files are real and which are pseudo data)
  3. for every .dta file: rows, columns, column labels, year range
  4. rows for our 20 sample firms, if the files carry tickers or names
Nothing is changed in the package.
"""
import re
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from common.config import INTERIM, RAW  # noqa: E402

PKG = RAW / "babina2024"
OUT = INTERIM / "babina_inspection.txt"
KEY_FILES = ("ai_firm_map", "ai_firm_map_aitech", "bg_compustat_allai", "reg_sample_bg")


def rtf_to_text(rtf: str) -> str:
    """Rough RTF -> text, good enough to read a readme."""
    text = re.sub(r"\\'([0-9a-f]{2})", lambda m: bytes.fromhex(m.group(1)).decode("latin-1"), rtf)
    text = text.replace("\\_", "_").replace("\\{", "(").replace("\\}", ")")
    text = re.sub(r"\\par[d]?\b ?", "\n", text)
    text = re.sub(r"\{\\\*[^{}]*\}", "", text)
    text = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", text)
    text = re.sub(r"[{}]", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def describe_dta(path: Path, lines: list, sample_tickers: list) -> None:
    try:
        reader = pd.read_stata(path, iterator=True)
        labels = reader.variable_labels()
        df = reader.read()
    except Exception as e:  # noqa: BLE001
        lines.append(f"  could not read: {e}")
        return
    lines.append(f"  rows={len(df):,}  columns={df.shape[1]}")
    for c in df.columns[:40]:
        lab = labels.get(c, "")
        lines.append(f"    {c:<28} {str(df[c].dtype):<10} {lab[:70]}")
    if df.shape[1] > 40:
        lines.append(f"    ... {df.shape[1] - 40} more columns")
    for ycol in [c for c in df.columns if c.lower() in ("year", "fyear", "datadate", "yr")]:
        lines.append(f"  {ycol}: {df[ycol].min()} to {df[ycol].max()}")
    if path.stem in KEY_FILES:
        lines.append("  first rows:")
        lines.append("    " + df.head(5).to_string(max_cols=12).replace("\n", "\n    "))
        id_cols = [c for c in df.columns if c.lower() in ("tic", "ticker", "conm", "company", "name", "gvkey", "cik")]
        lines.append(f"  identifier columns: {id_cols or 'none found'}")
        for c in id_cols:
            if c.lower() in ("tic", "ticker"):
                hit = df[df[c].astype(str).str.upper().isin(sample_tickers)]
                lines.append(f"  our sample firms found by {c}: {sorted(hit[c].astype(str).unique())}")


def main():
    if not PKG.exists():
        sys.exit(f"Folder not found: {PKG}")
    lines = [f"Babina et al. (2024) package at {PKG}", ""]
    try:
        tickers = pd.read_csv(INTERIM / "sample_firms.csv").ticker.str.upper().tolist()
    except FileNotFoundError:
        tickers = []

    for readme in sorted(PKG.rglob("readme*")):
        lines += ["=" * 90, f"README: {readme.relative_to(PKG)}", "=" * 90]
        raw = readme.read_text(encoding="latin-1", errors="ignore")
        lines.append(rtf_to_text(raw) if readme.suffix.lower() == ".rtf" else raw)

    for xl in sorted(PKG.rglob("*.xlsx")):
        lines += ["=" * 90, f"SPREADSHEET: {xl.relative_to(PKG)}", "=" * 90]
        try:
            for sheet, df in pd.read_excel(xl, sheet_name=None).items():
                lines.append(f"[sheet {sheet}]")
                lines.append(df.to_string(max_colwidth=80))
        except ImportError:
            lines.append("  (install openpyxl to read: python -m pip install openpyxl)")

    lines += ["=" * 90, "DATA FILES", "=" * 90]
    for f in sorted(PKG.rglob("*.dta"), key=lambda p: (p.stem not in KEY_FILES, p.name)):
        lines.append(f"\n## {f.relative_to(PKG)}  ({f.stat().st_size / 1e6:,.1f} MB)")
        describe_dta(f, lines, tickers)

    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Report written to {OUT}  ({len(lines):,} lines). Attach this file in the chat.")


if __name__ == "__main__":
    main()
