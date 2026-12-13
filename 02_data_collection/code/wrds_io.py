"""Small helpers around the `wrds` package, shared by the WRDS scripts.

WRDS renames tables now and then (CRSP moved from the legacy "SIZ" files,
e.g. crsp.dsf, to the "CIZ" files, e.g. crsp.dsf_v2, in 2024-25). Every pull
therefore lists the table names it accepts, newest first, and uses the first
one this account can read.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common.config import RAW, WRDS_USERNAME  # noqa: E402

WRDS_RAW = RAW / "wrds"
WRDS_RAW.mkdir(parents=True, exist_ok=True)


def connect():
    """Open a WRDS connection. The first run asks for the password and offers
    to save it in ~/.pgpass (answer y); WRDS then sends a Duo push to approve."""
    import wrds
    if not WRDS_USERNAME:
        sys.exit("Add WRDS_USERNAME=<your WRDS username> to the .env file first.")
    return wrds.Connection(wrds_username=WRDS_USERNAME)


def readable(db, table: str) -> bool:
    """True if this account can query lib.table."""
    try:
        db.raw_sql(f"select * from {table} limit 1")
        return True
    except Exception:
        return False


def first_readable(db, candidates: list[str]) -> str | None:
    for t in candidates:
        if readable(db, t):
            return t
    return None


def sql_list(values) -> str:
    """('a','b') literal for an IN clause; values are identifiers we control."""
    vals = sorted({str(v) for v in values if pd.notna(v)})
    if not vals:
        return "(NULL)"
    return "(" + ",".join("'" + v.replace("'", "''") + "'" for v in vals) + ")"


def query(db, table: str, cols: list[str], where: str, date_cols=(), rename=None):
    """Select named columns; if WRDS has renamed one, retry with every column so a
    single changed name does not lose the table. Returns (frame, note)."""
    rename = rename or {}
    def run(select):
        df = db.raw_sql(f"select {select} from {table} where {where}")
        df = df.rename(columns=rename)
        for c in date_cols:
            if c in df:
                df[c] = pd.to_datetime(df[c], errors="coerce")
        return df
    try:
        return run(", ".join(cols)), ""
    except Exception as e:
        first = str(e).splitlines()[0][:150]
        print(f"  named columns failed ({first}); retrying with all columns")
        return run("*"), "all columns (a named column was missing)"


def save(df: pd.DataFrame, name: str) -> Path:
    path = WRDS_RAW / f"{name}.parquet"
    df.to_parquet(path, index=False)
    return path
