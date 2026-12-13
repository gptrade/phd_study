"""Step 6: confirm the firm identifiers on WRDS.

For each sample firm (02_data_collection/output/sample_firms.csv) this script
  1. checks the hand-written gvkey (sample_gvkey.csv) against Compustat's CIK,
     and finds the right gvkey from the CIK if they disagree;
  2. finds the CRSP PERMNO through the CRSP/Compustat Merged link table;
  3. finds the I/B/E/S ticker through the WRDS I/B/E/S-CRSP link;
  4. reads the CRSP primary exchange on the ranking date (30 Nov 2022), to
     confirm every firm was Nasdaq-listed then. Walmart and Linde, excluded
     by hand as NYSE-listed, are checked too.

Writes
  data/interim/wrds_links.parquet              full link table (licensed: not committed)
  02_data_collection/output/wrds_link_check.csv  yes/no checks only (safe to commit)

Run:  python 02_data_collection/code/06_wrds_links.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from common.config import INTERIM, SIZE_DATE  # noqa: E402
from wrds_io import connect, first_readable, sql_list  # noqa: E402

OUT = HERE.parent / "output"
# Excluded by hand as NYSE-listed on SIZE_DATE; confirm with CRSP
EXTRA_CHECK = {"WMT": 104169, "LIN": 1707925}


def cik10(x) -> str:
    return str(int(x)).zfill(10)


def load_sample() -> pd.DataFrame:
    firms = pd.read_csv(OUT / "sample_firms.csv")[["rank", "cik", "ticker", "name"]]
    gv = pd.read_csv(OUT / "sample_gvkey.csv")[["ticker", "gvkey"]]
    s = firms.merge(gv, on="ticker", how="left").copy()
    extra = pd.DataFrame({"ticker": list(EXTRA_CHECK), "cik": list(EXTRA_CHECK.values()),
                          "rank": None, "name": None, "gvkey": None})
    s = pd.concat([s, extra], ignore_index=True).copy()
    s["cik10"] = s["cik"].map(cik10)
    s["gvkey"] = s["gvkey"].map(lambda g: str(int(g)).zfill(6) if pd.notna(g) else None)
    return s


def check_gvkeys(db, s: pd.DataFrame) -> pd.DataFrame:
    comp = db.raw_sql(
        "select gvkey, cik, conm from comp.company "
        f"where cik in {sql_list(s.cik10)} or gvkey in {sql_list(s.gvkey)}")
    by_gv = comp.set_index("gvkey")
    by_cik = comp.dropna(subset=["cik"]).groupby("cik")["gvkey"].apply(list)
    rows = []
    for r in s.itertuples():
        hand = r.gvkey
        cik_of_hand = by_gv["cik"].get(hand) if hand in by_gv.index else None
        from_cik = by_cik.get(r.cik10, [])
        ok = hand is not None and cik_of_hand == r.cik10
        use = hand if ok else (from_cik[0] if len(from_cik) == 1 else hand)
        rows.append({"ticker": r.ticker, "gvkey_hand": hand, "gvkey": use,
                     "gvkey_confirmed": ok,
                     "gvkey_from_cik": ";".join(from_cik),
                     "comp_name": by_gv["conm"].get(use) if use in by_gv.index else None})
    return s.merge(pd.DataFrame(rows), on="ticker", suffixes=("_hand_in", ""))


def add_permno(db, s: pd.DataFrame) -> pd.DataFrame:
    link = db.raw_sql(
        "select gvkey, lpermno as permno, linktype, linkprim, "
        "linkdt::text as linkdt, linkenddt::text as linkenddt "
        "from crsp.ccmxpf_lnkhist "
        f"where gvkey in {sql_list(s.gvkey)} "
        "and linktype in ('LU','LC') and linkprim in ('P','C')")
    link["linkdt"] = pd.to_datetime(link["linkdt"], errors="coerce")
    link["linkenddt"] = pd.to_datetime(link["linkenddt"], errors="coerce")  # NULL = still active
    d = pd.Timestamp(SIZE_DATE)
    link["linkenddt"] = link["linkenddt"].fillna(pd.Timestamp("2099-12-31"))
    on = link[(link.linkdt <= d) & (link.linkenddt >= d)]
    on = on.sort_values("linkprim", ascending=False).drop_duplicates("gvkey")  # P before C
    out = s.merge(on[["gvkey", "permno"]], on="gvkey", how="left")
    out["permno"] = out["permno"].astype("Int64")
    return out


def add_exchange(db, s: pd.DataFrame) -> pd.DataFrame:
    """Primary exchange on SIZE_DATE: CIZ files first, legacy SIZ as fallback."""
    permnos = s.permno.dropna().astype(int).astype(str)
    plist = "(" + ",".join(permnos) + ")" if len(permnos) else "(NULL)"
    t = first_readable(db, ["crsp.stksecurityinfohist", "crsp.stocknames"])
    if t == "crsp.stksecurityinfohist":
        x = db.raw_sql(
            "select permno, primaryexch "
            f"from {t} where permno in {plist} "
            f"and secinfostartdt <= '{SIZE_DATE}' and secinfoenddt >= '{SIZE_DATE}'")
        x["nasdaq"] = x["primaryexch"].eq("Q")
        x["exchange"] = x["primaryexch"].map({"Q": "Nasdaq", "N": "NYSE", "A": "NYSE American"})
    elif t == "crsp.stocknames":
        x = db.raw_sql(
            "select permno, exchcd "
            f"from {t} where permno in {plist} "
            f"and namedt <= '{SIZE_DATE}' and nameenddt >= '{SIZE_DATE}'")
        x["nasdaq"] = x["exchcd"].eq(3)
        x["exchange"] = x["exchcd"].map({1: "NYSE", 2: "NYSE American", 3: "Nasdaq"})
    else:
        print("  no CRSP names table readable: exchange not checked")
        return s.assign(exchange=None, nasdaq_on_size_date=None)
    x = x.drop_duplicates("permno")[["permno", "exchange", "nasdaq"]]
    x["permno"] = x["permno"].astype("Int64")
    print(f"  exchange from {t}")
    return s.merge(x.rename(columns={"nasdaq": "nasdaq_on_size_date"}), on="permno", how="left")


def add_ibes(db, s: pd.DataFrame) -> pd.DataFrame:
    t = first_readable(db, ["wrdsapps_link_crsp_ibes.ibcrsphist", "wrdsapps.ibcrsphist"])
    if t is None:
        print("  I/B/E/S-CRSP link table not readable: ibes_ticker left empty")
        return s.assign(ibes_ticker=None)
    permnos = s.permno.dropna().astype(int).astype(str)
    x = db.raw_sql(
        f"select ticker as ibes_ticker, permno, sdate::text as sdate, edate::text as edate, score "
        f"from {t} where permno in ({','.join(permnos)})")
    x["sdate"] = pd.to_datetime(x["sdate"], errors="coerce")
    x["edate"] = pd.to_datetime(x["edate"], errors="coerce")
    d = pd.Timestamp(SIZE_DATE)
    x = x[(x.sdate <= d) & (x.edate.fillna(pd.Timestamp('2099-12-31')) >= d)]
    x = x.sort_values("score").drop_duplicates("permno")      # score 1 = best match
    x["permno"] = x["permno"].astype("Int64")
    print(f"  I/B/E/S link from {t}")
    return s.merge(x[["permno", "ibes_ticker", "score"]].rename(columns={"score": "ibes_score"}),
                   on="permno", how="left")


def main():
    s = load_sample()
    db = connect()
    print("Checking gvkeys against Compustat CIKs...")
    s = check_gvkeys(db, s)
    print("Linking to CRSP...")
    s = add_permno(db, s)
    s = add_exchange(db, s)
    print("Linking to I/B/E/S...")
    s = add_ibes(db, s)
    db.close()

    s["in_sample"] = s["rank"].notna()
    s.to_parquet(INTERIM / "wrds_links.parquet", index=False)

    check = pd.DataFrame({
        "ticker": s.ticker, "in_sample": s.in_sample,
        "gvkey_confirmed": s.gvkey_confirmed,
        "gvkey_changed": s.gvkey.ne(s.gvkey_hand) & s.gvkey_hand.notna(),
        "permno_found": s.permno.notna(),
        "ibes_found": s.ibes_ticker.notna(),
        "exchange_2022_11_30": s.exchange,
    })
    check.to_csv(OUT / "wrds_link_check.csv", index=False)
    print()
    print(check.to_string(index=False))

    smp = s[s.in_sample]
    problems = smp[~smp.gvkey_confirmed.astype(bool) | smp.permno.isna() | smp.ibes_ticker.isna()
                   | ~smp.nasdaq_on_size_date.fillna(False).astype(bool)]
    print()
    if problems.empty:
        print("All 20 firms: gvkey confirmed, PERMNO and I/B/E/S ticker found, Nasdaq on 2022-11-30.")
    else:
        print("Check these firms:")
        print(problems[["ticker", "gvkey_hand", "gvkey_from_cik", "gvkey", "permno",
                        "ibes_ticker", "exchange"]].to_string(index=False))
    for t in EXTRA_CHECK:
        ex = s.loc[s.ticker == t, "exchange"].iloc[0]
        print(f"{t} (excluded by hand as not Nasdaq): CRSP exchange on {SIZE_DATE} = {ex}")
    print(f"\nSaved {INTERIM / 'wrds_links.parquet'}\nSaved {OUT / 'wrds_link_check.csv'}")


if __name__ == "__main__":
    main()
