"""Step 8: build the document-level analysis panel.

One row per scored document (10-K MD&A, 10-Q MD&A, earnings release), joining:

  AI share        04_ai_score  ai_score_<vocab>.parquet   alpha, n_sentences, post
  Identifiers     step 06      wrds_links.parquet         gvkey, permno, ibes_ticker
  Firm controls   Compustat    comp_fundq                 size, market-to-book, leverage, ROA, R&D,
                                                          loss, rdq (announcement date)
  AI exposure     Babina data  ai_exposure.csv            ai_share_pre, high_ai_exposure
  Analysts        I/B/E/S      ibes_detail, ibes_actuals  for the NEXT fiscal quarter, around the
                                                          document's filing date (below)
  Market          CRSP + Compustat daily, Fama-French     returns and volume around the filing date

Event day 0 = the document's filing date (for earnings releases, the release).

Analyst measures (target = the next fiscal quarter after the document's period):
  n_analysts_post  analysts with a forecast in [+1, +30] trading-calendar days
  disp_pre/_post   std of each analyst's latest forecast in [-90, -1] / [+1, +30], over price
  ferr_post        |mean forecast in [+1, +30] - actual EPS| / price
  rev_share        share of analysts with a pre forecast who revise in [+1, +30]
  abs_rev          mean |post - pre forecast| / price over those analysts
Price = closing price on day -1.

Market measures:
  car_m1p1         market-adjusted return, days -1 to +1 (return minus Fama-French market)
  abs_car_m1p1     its absolute value
  abvol_0p1        log(mean volume days 0..+1 / mean volume days -60..-11)
  vol_post / vol_pre  std of market-adjusted daily return, days +2..+21 / -60..-11

Daily returns: CRSP up to its last date (31 Dec 2025 in this subscription); after
that, total returns from Compustat daily prices (prccd / ajexdi * trfd). The
overlap years check that the two agree (02_data_collection/output/returns_check.csv).

Writes
  data/processed/panel_docs_<vocab>.parquet         (licensed data: not committed)
  02_data_collection/output/panel_coverage_<vocab>.csv  non-missing counts (committed)
  02_data_collection/output/returns_check.csv           CRSP vs Compustat agreement (committed)

Run:  python 02_data_collection/code/08_build_panel.py --vocab adj
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from common.config import INTERIM, PROCESSED, RAW  # noqa: E402

OUT = HERE.parent / "output"
WRDS = RAW / "wrds"


# ---------------------------------------------------------------- daily returns
def secd_returns(secd: pd.DataFrame, today: pd.Timestamp) -> tuple[pd.DataFrame, int]:
    """Total daily returns from Compustat prices. Rows dated after `today`, or
    without a price, are dropped (Compustat carries a few placeholder days)."""
    d = secd.copy()
    for c in ("prccd", "ajexdi", "trfd", "cshtrd"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["date"] = pd.to_datetime(d["datadate"])
    bad = (d.date > today) | d.prccd.isna() | d.ajexdi.isna() | (d.ajexdi == 0)
    d = d[~bad].sort_values(["gvkey", "date"])
    d["trfd"] = d["trfd"].fillna(1.0)
    idx = d.prccd / d.ajexdi * d.trfd
    d["ret"] = idx / idx.groupby(d.gvkey).shift(1) - 1
    d["vol"] = d["cshtrd"]
    d["prc"] = d["prccd"]
    return d[["gvkey", "date", "ret", "prc", "vol"]], int(bad.sum())


def combine_returns(crsp, secd_r, links):
    """CRSP until its last date, Compustat after; both keyed by gvkey."""
    crsp = crsp.copy()
    for col in ("ret", "prc", "vol"):
        crsp[col] = pd.to_numeric(crsp[col], errors="coerce")
    crsp["prc"] = crsp["prc"].abs()
    c = crsp.merge(links[["permno", "gvkey"]], on="permno")
    c = c[["gvkey", "date", "ret", "prc", "vol"]].assign(source="crsp")
    last = c.date.max()
    s = secd_r[secd_r.date > last].assign(source="compustat")
    both = c.merge(secd_r, on=["gvkey", "date"], suffixes=("_c", "_s")).dropna(subset=["ret_c", "ret_s"])
    check = both.groupby("gvkey").apply(
        lambda g: pd.Series({"days": len(g), "corr": g.ret_c.corr(g.ret_s),
                             "mean_abs_diff_bp": 1e4 * (g.ret_c - g.ret_s).abs().mean()}),
        include_groups=False).reset_index()
    out = pd.concat([c, s], ignore_index=True).sort_values(["gvkey", "date"])
    return out, check, last


# ---------------------------------------------------------------- market measures
def market_measures(docs, daily, ff):
    """Event-window measures for each document. Day 0 = first trading day on or
    after the filing date."""
    mkt = ff[["date", "mktrf", "rf"]].copy()
    mkt[["mktrf", "rf"]] = mkt[["mktrf", "rf"]].apply(pd.to_numeric, errors="coerce")
    if mkt.mktrf.abs().max() > 1:                      # FF in percent on some WRDS tables
        mkt[["mktrf", "rf"]] /= 100
    mkt["mkt"] = mkt.mktrf + mkt.rf
    d = daily.merge(mkt[["date", "mkt"]], on="date", how="left")
    d["ar"] = d.ret - d.mkt
    rows = []
    by_firm = {g: x.reset_index(drop=True) for g, x in d.groupby("gvkey")}
    for r in docs.itertuples():
        x = by_firm.get(r.gvkey)
        res = {"accession": r.accession}
        if x is None:
            rows.append(res)
            continue
        i0 = x.date.searchsorted(pd.Timestamp(r.filing_date))
        if i0 >= len(x) or i0 < 61:
            rows.append(res)
            continue
        w = lambda a, b: x.iloc[i0 + a: i0 + b + 1]
        ev, est, post = w(-1, 1), w(-60, -11), w(2, 21)
        res["event_date"] = x.date.iloc[i0]
        res["prc_m1"] = abs(x.prc.iloc[i0 - 1]) if pd.notna(x.prc.iloc[i0 - 1]) else np.nan
        if ev.ar.notna().sum() == 3:
            res["car_m1p1"] = ev.ar.sum()
            res["abs_car_m1p1"] = abs(res["car_m1p1"])
        if est.vol.mean() > 0 and len(w(0, 1)) == 2:
            res["abvol_0p1"] = np.log(w(0, 1).vol.mean() / est.vol.mean())
        res["vol_pre"] = est.ar.std() if est.ar.notna().sum() >= 40 else np.nan
        res["vol_post"] = post.ar.std() if post.ar.notna().sum() >= 15 else np.nan
        rows.append(res)
    return pd.DataFrame(rows).reindex(columns=["accession", "event_date", "prc_m1", "car_m1p1",
        "abs_car_m1p1", "abvol_0p1", "vol_pre", "vol_post"])


# ---------------------------------------------------------------- analyst measures
def analyst_measures(docs, det, act):
    """Forecasts for the next fiscal quarter around each document's filing date."""
    # Quarterly forecasts, chosen by the quarter they target (fpedats), not by horizon:
    # before a release, next quarter's forecasts carry fpi 7 (two quarters ahead);
    # after it, the same quarter is fpi 6. Keeping fpi 6 only loses the pre forecasts.
    det = det[det.fpi.astype(str).isin(["6", "7"]) & det.value.notna()].copy()
    det["value"] = pd.to_numeric(det["value"], errors="coerce")
    det["fpedats"] = pd.to_datetime(det.fpedats)
    det["anndats"] = pd.to_datetime(det.anndats)
    act = act[act.pdicity.astype(str).str.upper().str.startswith("QTR")].copy()
    act["pends"] = pd.to_datetime(act.pends)
    act["value"] = pd.to_numeric(act["value"], errors="coerce")
    actual = act.drop_duplicates(["ticker", "pends"], keep="last").set_index(["ticker", "pends"]).value
    by_tic = {t: x for t, x in det.groupby("ticker")}
    rows = []
    for r in docs.itertuples():
        res = {"accession": r.accession}
        x = by_tic.get(r.ibes_ticker)
        if x is None or pd.isna(r.prc_m1) or r.prc_m1 <= 0:
            rows.append(res)
            continue
        f, pe = pd.Timestamp(r.filing_date), pd.Timestamp(r.period_end)
        nxt = x[x.fpedats > pe + pd.Timedelta(days=20)].fpedats
        if nxt.empty:
            rows.append(res)
            continue
        target = nxt.min()
        t = x[x.fpedats == target]
        pre = t[t.anndats.between(f - pd.Timedelta(days=90), f - pd.Timedelta(days=1))]
        post = t[t.anndats.between(f + pd.Timedelta(days=1), f + pd.Timedelta(days=30))]
        pre = pre.sort_values("anndats").groupby("analys").value.last()
        post = post.sort_values("anndats").groupby("analys").value.last()
        p = r.prc_m1
        res.update({"target_fpedats": target, "n_analysts_pre": len(pre), "n_analysts_post": len(post),
                    "disp_pre": pre.std() / p if len(pre) >= 2 else np.nan,
                    "disp_post": post.std() / p if len(post) >= 2 else np.nan})
        a = actual.get((r.ibes_ticker, target), np.nan)
        if len(post) and pd.notna(a):
            res["ferr_post"] = abs(post.mean() - a) / p
        common = pre.index.intersection(post.index)
        if len(pre):
            res["rev_share"] = len(common) / len(pre)
        if len(common):
            res["abs_rev"] = (post[common] - pre[common]).abs().mean() / p
        rows.append(res)
    return pd.DataFrame(rows).reindex(columns=["accession", "target_fpedats", "n_analysts_pre",
        "n_analysts_post", "disp_pre", "disp_post", "ferr_post", "rev_share", "abs_rev"])


# ---------------------------------------------------------------- firm controls
def controls(docs, fundq):
    """Latest Compustat quarter whose datadate is within 20 days of the period end."""
    q = fundq.copy()
    for c in ("atq", "cshoq", "prccq", "ceqq", "ibq", "xrdq", "saleq", "dlttq", "dlcq"):
        if c in q:
            q[c] = pd.to_numeric(q[c], errors="coerce")
    q["datadate"] = pd.to_datetime(q.datadate)
    q = q.sort_values("datadate")
    debt = q["dlttq"].fillna(0) + q["dlcq"].fillna(0)
    q["size"] = np.log(q.atq.where(q.atq > 0))
    q["mve"] = q.cshoq * q.prccq
    q["mtb"] = q.mve / q.ceqq.where(q.ceqq > 0)
    q["lev"] = debt / q.atq
    q["roa"] = q.ibq / q.atq
    q["loss"] = (q.ibq < 0).astype(float)
    q["rd_sales"] = q.xrdq.fillna(0) / q.saleq.where(q.saleq > 0)
    keep = ["gvkey", "datadate", "rdq", "size", "mtb", "lev", "roa", "loss", "rd_sales", "mve"]
    q = q[keep].dropna(subset=["gvkey", "datadate"])
    d = docs[["accession", "gvkey", "period_end"]].dropna(subset=["gvkey", "period_end"]).copy()
    # merge_asof needs identical key types: plain Python strings and nanosecond dates
    # (pandas 3 reads parquet text as a different string type than it builds in memory)
    for x in (q, d):
        x["gvkey"] = x["gvkey"].astype(str).astype(object)
    q["datadate"] = pd.to_datetime(q.datadate).astype("datetime64[ns]")
    d["period_end"] = pd.to_datetime(d.period_end).astype("datetime64[ns]")
    d = d.sort_values("period_end")
    q = q.sort_values("datadate")
    m = pd.merge_asof(d, q, left_on="period_end", right_on="datadate", by="gvkey",
                      direction="nearest", tolerance=pd.Timedelta(days=20))
    return m.drop(columns=["gvkey", "period_end"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vocab", default="adj")
    args = ap.parse_args()

    docs = pd.read_parquet(PROCESSED / f"ai_score_{args.vocab}.parquet")
    links = pd.read_parquet(INTERIM / "wrds_links.parquet")
    links = links[links.in_sample][["ticker", "gvkey", "permno", "ibes_ticker"]]
    # the corrected gvkey file is the reference (step 06 may predate a correction)
    gv = pd.read_csv(OUT / "sample_gvkey.csv")[["ticker", "gvkey"]]
    gv["gvkey"] = gv.gvkey.map(lambda g: str(int(g)).zfill(6))
    links = links.drop(columns="gvkey").merge(gv, on="ticker")
    docs["ticker"] = docs["ticker"].astype(str).astype(object)
    links["ticker"] = links["ticker"].astype(str).astype(object)
    docs = docs.merge(links, on="ticker", how="left")
    docs["filing_date"] = pd.to_datetime(docs.filing_date)
    print(f"{len(docs):,} documents, {docs.ticker.nunique()} firms")

    today = pd.Timestamp.today().normalize()
    secd_r, dropped = secd_returns(pd.read_parquet(WRDS / "comp_secd.parquet"), today)
    crsp = pd.read_parquet(WRDS / "crsp_daily.parquet")
    crsp["date"] = pd.to_datetime(crsp.date)
    daily, check, crsp_last = combine_returns(crsp, secd_r, links)
    check.round(4).to_csv(OUT / "returns_check.csv", index=False)
    print(f"Daily returns: CRSP to {crsp_last.date()}, Compustat after "
          f"({dropped} Compustat rows dropped: dated after today or no price).")
    print(f"  CRSP vs Compustat daily returns, overlap: median corr {check['corr'].median():.4f}, "
          f"lowest {check['corr'].min():.4f} ({check.loc[check['corr'].idxmin(), 'gvkey']})")

    ff = pd.read_parquet(WRDS / "ff_daily.parquet")
    ff["date"] = pd.to_datetime(ff.date)
    mk = market_measures(docs, daily, ff)
    docs = docs.merge(mk, on="accession", how="left")
    docs = docs.merge(controls(docs, pd.read_parquet(WRDS / "comp_fundq.parquet")), on="accession", how="left")
    an = analyst_measures(docs, pd.read_parquet(WRDS / "ibes_detail.parquet"),
                          pd.read_parquet(WRDS / "ibes_actuals.parquet"))
    docs = docs.merge(an, on="accession", how="left")

    exp = pd.read_csv(PROCESSED / "ai_exposure.csv")
    tick = "ticker" if "ticker" in exp.columns else exp.columns[0]
    exp = exp.rename(columns={tick: "ticker"})[["ticker", "ai_share_pre"]]
    med = exp.ai_share_pre.median()
    exp["high_ai_exposure"] = (exp.ai_share_pre > med).astype(float).where(exp.ai_share_pre.notna())
    docs = docs.merge(exp, on="ticker", how="left")

    path = PROCESSED / f"panel_docs_{args.vocab}.parquet"
    docs.to_parquet(path, index=False)

    show = ["alpha", "size", "mtb", "roa", "car_m1p1", "abvol_0p1", "vol_post",
            "n_analysts_pre", "n_analysts_post", "disp_pre", "disp_post", "ferr_post",
            "rev_share", "abs_rev", "ai_share_pre"]
    cov = docs.groupby("doc_type")[[c for c in show if c in docs]].count()
    cov.insert(0, "documents", docs.groupby("doc_type").size())
    cov.to_csv(OUT / f"panel_coverage_{args.vocab}.csv")
    print("\nNon-missing values by document type:")
    print(cov.T.to_string())
    print(f"\nSaved {path}")


if __name__ == "__main__":
    main()
