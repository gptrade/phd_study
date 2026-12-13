"""Step 7: download Compustat, CRSP, I/B/E/S and Fama-French data for the sample.

Needs step 6 first (data/interim/wrds_links.parquet). Every table is saved
under data/raw/wrds/ (licensed: never committed). A summary with row counts and
date ranges only goes to 02_data_collection/output/wrds_summary.csv.

| File                    | Source                         | Used for                                  |
|-------------------------|--------------------------------|-------------------------------------------|
| comp_funda              | comp.funda                     | annual controls: size, leverage, ROA, R&D |
| comp_fundq              | comp.fundq                     | quarterly controls; rdq = announcement date |
| crsp_daily              | crsp.dsf_v2 (or legacy dsf)    | returns, volume, prices: event studies    |
| comp_secd               | comp.secd (primary issue)      | daily prices after CRSP's last update (2026) |
| ff_daily                | ff.factors_daily               | market and factor returns: abnormal returns |
| ibes_summary            | ibes.statsum_epsus             | consensus, dispersion, number of analysts |
| ibes_detail             | ibes.det_epsus                 | analyst-level forecasts: revisions, accuracy |
| ibes_actuals            | ibes.actu_epsus                | actual EPS and announcement dates          |

Run:            python 02_data_collection/code/07_wrds_download.py
One table only: python 02_data_collection/code/07_wrds_download.py --only crsp_daily
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from common.config import INTERIM  # noqa: E402
from wrds_io import connect, first_readable, query, save, sql_list  # noqa: E402

OUT = HERE.parent / "output"
# Lags and pre-periods need data before the text sample (FY2019): start in 2016.
# The end covers results for Q3 2026, announced up to November 2026.
START, END = "2016-01-01", "2026-12-31"

COMP_FILTER = "indfmt='INDL' and datafmt='STD' and popsrc='D' and consol='C'"


def comp_funda(db, links):
    return query(db, "comp.funda",
        ["gvkey", "datadate", "fyear", "fyr", "cik", "tic", "sich",
         "at", "lt", "ceq", "seq", "dltt", "dlc", "che", "act", "lct",
         "sale", "revt", "cogs", "xsga", "xrd", "oibdp", "oiadp", "ib", "ni", "epspx", "epspi",
         "dvc", "oancf", "capx", "emp", "csho", "prcc_f", "ajex"],
        f"gvkey in {sql_list(links.gvkey)} and {COMP_FILTER} "
        f"and datadate between '{START}' and '{END}'", date_cols=["datadate"])


def comp_fundq(db, links):
    return query(db, "comp.fundq",
        ["gvkey", "datadate", "fyearq", "fqtr", "fyr", "rdq", "tic",
         "atq", "ltq", "ceqq", "seqq", "dlttq", "dlcq", "cheq",
         "saleq", "revtq", "cogsq", "xsgaq", "xrdq", "oiadpq", "ibq", "niq",
         "epspxq", "epspiq", "cshoq", "prccq", "ajexq"],
        f"gvkey in {sql_list(links.gvkey)} and {COMP_FILTER} "
        f"and datadate between '{START}' and '{END}'", date_cols=["datadate", "rdq"])


def crsp_daily(db, links):
    permnos = ",".join(links.permno.dropna().astype(int).astype(str))
    t = first_readable(db, ["crsp.dsf_v2", "crsp.dsf"])
    if t == "crsp.dsf_v2":        # CIZ format (current)
        df, note = query(db, t,
            ["permno", "dlycaldt", "dlyret", "dlyretx", "dlyprc", "dlyvol", "shrout", "dlycap"],
            f"permno in ({permnos}) and dlycaldt between '{START}' and '{END}'",
            date_cols=["date"],
            rename={"dlycaldt": "date", "dlyret": "ret", "dlyretx": "retx", "dlyprc": "prc",
                    "dlyvol": "vol", "dlycap": "mktcap_k"})
    elif t == "crsp.dsf":         # legacy SIZ format
        df, note = query(db, t, ["permno", "date", "ret", "retx", "prc", "vol", "shrout"],
            f"permno in ({permnos}) and date between '{START}' and '{END}'", date_cols=["date"])
        df["prc"] = df["prc"].abs()   # negative = bid/ask midpoint
    else:
        raise RuntimeError("No CRSP daily stock file readable (crsp.dsf_v2 or crsp.dsf)")
    df["source_table"] = t
    return df, note


def comp_secd(db, links):
    """Compustat daily prices for each firm's primary US share class.

    The CRSP daily file in this subscription ends on the last annual update
    (31 Dec 2025 when first run, 13 Dec 2026); Compustat's daily file runs to
    the latest weeks. Total return = (prccd/ajexdi*trfd) / previous - 1.
    The 2016-2025 overlap with CRSP is the check that both agree."""
    where = (f"s.gvkey in {sql_list(links.gvkey)} "
             f"and s.datadate between '{START}' and '{END}'")
    cols = ("s.gvkey, s.iid, s.datadate::text as datadate, s.prccd, s.ajexdi, s.trfd, "
            "s.cshtrd, s.cshoc, s.curcdd")
    try:      # primary US issue from comp.company.priusa
        df = db.raw_sql(f"select {cols} from comp.secd s join comp.company c "
                        f"on s.gvkey = c.gvkey and s.iid = c.priusa where {where}")
        note = "primary issue (priusa)"
    except Exception as e:
        print(f"  priusa join failed ({str(e).splitlines()[0][:100]}); taking iid '01'")
        df = db.raw_sql(f"select {cols} from comp.secd s where {where} and s.iid = '01'")
        note = "iid 01 (priusa not available)"
    df["datadate"] = pd.to_datetime(df["datadate"], errors="coerce")
    return df, note


def ff_daily(db, links):
    t = first_readable(db, ["ff.factors_daily", "ff_all.factors_daily"])
    if t is None:
        raise RuntimeError("Fama-French daily factors not readable")
    return query(db, t, ["*"], f"date between '{START}' and '{END}'", date_cols=["date"])


IBES_FPI = "('1','2','6','7')"   # 1, 2 = fiscal years ahead; 6, 7 = fiscal quarters ahead


def ibes_summary(db, links):
    return query(db, "ibes.statsum_epsus",
        ["ticker", "cusip", "statpers", "fpedats", "fpi", "fiscalp", "measure", "curcode",
         "numest", "numup", "numdown", "meanest", "medest", "stdev", "highest", "lowest",
         "actual", "anndats_act"],
        f"ticker in {sql_list(links.ibes_ticker)} and measure = 'EPS' and fpi in {IBES_FPI} "
        f"and statpers between '{START}' and '{END}'",
        date_cols=["statpers", "fpedats", "anndats_act"])


def ibes_detail(db, links):
    return query(db, "ibes.det_epsus",
        ["ticker", "analys", "estimator", "fpi", "fpedats", "anndats", "anntims", "revdats",
         "value", "measure", "pdf", "report_curr", "actual", "anndats_act"],
        f"ticker in {sql_list(links.ibes_ticker)} and measure = 'EPS' and fpi in {IBES_FPI} "
        f"and anndats between '{START}' and '{END}'",
        date_cols=["fpedats", "anndats", "revdats", "anndats_act"])


def ibes_actuals(db, links):
    return query(db, "ibes.actu_epsus",
        ["ticker", "pends", "pdicity", "anndats", "anntims", "value", "measure", "curr_act"],
        f"ticker in {sql_list(links.ibes_ticker)} and measure = 'EPS' "
        f"and pends between '{START}' and '{END}'", date_cols=["pends", "anndats"])


PULLS = {f.__name__: f for f in
         (comp_funda, comp_fundq, crsp_daily, comp_secd, ff_daily, ibes_summary, ibes_detail, ibes_actuals)}
DATE_COL = {"comp_secd": "datadate", "comp_funda": "datadate", "comp_fundq": "datadate", "crsp_daily": "date",
            "ff_daily": "date", "ibes_summary": "statpers", "ibes_detail": "anndats",
            "ibes_actuals": "pends"}
ID_COL = {"comp_secd": "gvkey", "comp_funda": "gvkey", "comp_fundq": "gvkey", "crsp_daily": "permno",
          "ibes_summary": "ticker", "ibes_detail": "ticker", "ibes_actuals": "ticker"}


def summarise(name, df, n_expected):
    d = pd.to_datetime(df[DATE_COL[name]], errors="coerce")
    idc = ID_COL.get(name)
    return {"table": name, "rows": len(df),
            "firms": df[idc].nunique() if idc else None, "firms_expected": n_expected if idc else None,
            "first_date": d.min().date() if len(df) else None,
            "last_date": d.max().date() if len(df) else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=list(PULLS), help="download one table")
    args = ap.parse_args()

    path = INTERIM / "wrds_links.parquet"
    if not path.exists():
        sys.exit("Run 06_wrds_links.py first.")
    links = pd.read_parquet(path)
    links = links[links["in_sample"]]
    print(f"{len(links)} firms; {links.permno.notna().sum()} with PERMNO, "
          f"{links.ibes_ticker.notna().sum()} with I/B/E/S ticker")

    db = connect()
    summary = []
    for name, pull in PULLS.items():
        if args.only and name != args.only:
            continue
        print(f"Downloading {name}...", flush=True)
        try:
            df, note = pull(db, links)
        except Exception as e:  # keep going: one missing subscription should not stop the rest
            print(f"  FAILED: {str(e).splitlines()[0][:200]}")
            summary.append({"table": name, "rows": 0, "error": str(e).splitlines()[0][:200]})
            continue
        p = save(df, name)
        summary.append({**summarise(name, df, len(links)), "note": note})
        print(f"  {len(df):,} rows -> {p}")
    db.close()

    s = pd.DataFrame(summary)
    s.to_csv(OUT / ("wrds_summary.csv" if not args.only else f"wrds_summary_{args.only}.csv"),
             index=False)
    print()
    print(s.to_string(index=False))


if __name__ == "__main__":
    main()
