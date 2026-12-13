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
    """True if this account can query lib.table (reads no data)."""
    try:
        db.raw_sql(f"select 1 as ok from {table} limit 1")
        return True
    except Exception:
        return False


def first_readable(db, candidates: list[str]) -> str | None:
    for t in candidates:
        if readable(db, t):
            return t
    return None


def column_types(db, table: str) -> dict[str, str]:
    """{column: data_type} from information_schema; empty if not visible."""
    schema, name = table.split(".")
    try:
        df = db.raw_sql(
            "select column_name, data_type from information_schema.columns "
            f"where table_schema = '{schema}' and table_name = '{name}'")
    except Exception:
        return {}
    return dict(zip(df["column_name"], df["data_type"]))


def is_datelike(data_type: str) -> bool:
    return "date" in data_type or "time" in data_type


def sql_list(values) -> str:
    """('a','b') literal for an IN clause; values are identifiers we control."""
    vals = sorted({str(v) for v in values if pd.notna(v)})
    if not vals:
        return "(NULL)"
    return "(" + ",".join("'" + v.replace("'", "''") + "'" for v in vals) + ")"


def query(db, table: str, cols: list[str], where: str, date_cols=(), rename=None):
    """Select columns from a WRDS table, safely.

    * Dates are fetched as text and parsed by pandas. psycopg2's own date
      conversion crashed Python 3.14 (segmentation fault) on 13 Dec 2026.
    * Columns WRDS has dropped or renamed are skipped and named in the note,
      instead of failing the whole table. cols = ["*"] takes every column.
    Returns (frame, note)."""
    rename = rename or {}
    types = column_types(db, table)
    if types:
        wanted = list(types) if cols == ["*"] else cols
        missing = [c for c in wanted if c not in types]
        use = [c for c in wanted if c in types]
        dated = {c for c in use if is_datelike(types[c])}
    else:                                   # catalogue not visible: trust the list
        if cols == ["*"]:
            raise RuntimeError(f"cannot list the columns of {table}")
        missing, use = [], cols
        dated = {c for c in use if rename.get(c, c) in date_cols}
    if not use:
        raise RuntimeError(f"none of the requested columns exist in {table}")
    select = ", ".join(f"{c}::text as {c}" if c in dated else c for c in use)
    df = db.raw_sql(f"select {select} from {table} where {where}")
    df = df.rename(columns=rename)
    parse = {c for c in dated if not types or "date" in types[c] or "timestamp" in types[c]}
    for c in {rename.get(c, c) for c in parse} | set(date_cols):
        if c in df:
            df[c] = pd.to_datetime(df[c], errors="coerce")
    note = f"missing columns: {', '.join(missing)}" if missing else ""
    if missing:
        print(f"  {note}")
    return df, note


def save(df: pd.DataFrame, name: str) -> Path:
    path = WRDS_RAW / f"{name}.parquet"
    df.to_parquet(path, index=False)
    return path
