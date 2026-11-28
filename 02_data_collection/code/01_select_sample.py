"""Step 1: select the 20 largest Nasdaq-listed US filers, measured BEFORE ChatGPT.

    python 02_data_collection/code/01_select_sample.py

Size = public float (dei:EntityPublicFloat, 10-K cover page): each firm's
latest value dated between FLOAT_FROM and SIZE_DATE (2022-11-30, ChatGPT's
release). Ranking on pre-treatment size avoids picking firms because of what
happened afterwards.

Each firm's own float history is read (SEC companyconcept API), so every
fiscal calendar is covered (e.g. Microsoft measures float on 31 Dec, Nvidia
at the end of July).

Sanity filter: some filers tag the float in the wrong unit, giving values
1,000x too large. A value is dropped when it is above MAX_FLOAT or more than
MAX_FLOAT_TO_ASSETS times the firm's total assets. Dropped firms are printed
and saved, so the filter can be checked.

Firms listed on Nasdaq today but not on SIZE_DATE (e.g. Walmart, moved in
Dec 2025) are excluded via NOT_NASDAQ_AT_SIZE_DATE in common/config.py.

Only firms that file 10-Ks (US domestic filers) are kept: foreign issuers
such as ASML or AstraZeneca file 20-F/6-K, with no comparable MD&A.

The first run reads ~3,000 small files from SEC (5-10 minutes); later runs
use the cache in data/raw/edgar/reference.

Outputs: data/interim/sample_firms.csv, a committed copy in
02_data_collection/output/sample_firms.csv, and
02_data_collection/output/sample_dropped.csv (firms removed by the filter).
"""
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from common.config import INTERIM, N_FIRMS, NOT_NASDAQ_AT_SIZE_DATE, RAW, SIZE_DATE  # noqa: E402
from edgar import DATA_API, FILES, get_json, submissions  # noqa: E402

CACHE = RAW / "edgar" / "reference"
FLOAT_FROM = "2021-06-01"       # ignore stale values from firms that stopped filing
MAX_FLOAT = 3.5e12              # no US firm's float exceeded this in 2021-22
MAX_FLOAT_TO_ASSETS = 50        # mega-caps in 2022 were 2-15x assets
CANDIDATES_CHECKED = 80         # sanity-check this many of the top floats
ANNUAL_FORMS = {"10-K", "10-K/A", "10-KT", "10-KT/A"}


def nasdaq_firms() -> pd.DataFrame:
    j = get_json(FILES + "company_tickers_exchange.json", CACHE / "company_tickers_exchange.json")
    df = pd.DataFrame(j["data"], columns=j["fields"])
    df = df[df.exchange == "Nasdaq"]
    # one row per CIK (Alphabet has GOOGL and GOOG); keep the first ticker
    return df.groupby("cik", as_index=False).agg(name=("name", "first"), ticker=("ticker", "first"))


def concept(cik: int, taxonomy: str, tag: str) -> dict:
    """One company's facts for one XBRL tag; {} if the firm never reported it."""
    cache = CACHE / "concepts" / f"{tag}_{cik:010d}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    try:
        obj = get_json(f"{DATA_API}api/xbrl/companyconcept/CIK{cik:010d}/{taxonomy}/{tag}.json")
    except FileNotFoundError:
        obj = {}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(obj))
    return obj


def latest_value(facts: dict, unit: str = "USD", start: str = FLOAT_FROM, end: str = SIZE_DATE):
    """(date, value) of the latest fact dated in [start, end] from an annual
    report; the original filing is preferred over an amendment."""
    rows = [f for f in facts.get("units", {}).get(unit, [])
            if start <= f.get("end", "") <= end and f.get("form") in ANNUAL_FORMS]
    if not rows:
        return None, None
    best = max(rows, key=lambda f: (f["end"], not f["form"].endswith("/A")))
    return best["end"], float(best["val"])


def sanity_reason(float_usd: float, assets_usd: float | None) -> str:
    """Empty string if the float looks plausible, otherwise why it is dropped."""
    if float_usd > MAX_FLOAT:
        return f"float above ${MAX_FLOAT / 1e12:.1f} trillion"
    if not assets_usd:
        return "no total assets reported to check against"
    if float_usd / assets_usd > MAX_FLOAT_TO_ASSETS:
        return f"float is {float_usd / assets_usd:,.0f}x total assets"
    return ""


def main():
    firms = nasdaq_firms()
    print(f"{len(firms):,} Nasdaq-listed companies; reading public float for each...")
    rows = []
    for i, f in enumerate(firms.itertuples(), 1):
        date, val = latest_value(concept(f.cik, "dei", "EntityPublicFloat"))
        if val:
            rows.append({"cik": f.cik, "ticker": f.ticker, "name": f.name,
                         "float_date": date, "public_float_usd": val})
        if i % 250 == 0:
            print(f"  {i:,}/{len(firms):,}")
    ranked = pd.DataFrame(rows).sort_values("public_float_usd", ascending=False)

    keep, dropped = [], []
    for r in ranked.head(CANDIDATES_CHECKED).itertuples(index=False):
        if len(keep) == N_FIRMS:
            break
        _, assets = latest_value(concept(r.cik, "us-gaap", "Assets"), start="2021-01-01")
        reason = sanity_reason(r.public_float_usd, assets)
        if not reason and r.ticker in NOT_NASDAQ_AT_SIZE_DATE:
            reason = "not on Nasdaq at ranking date: " + NOT_NASDAQ_AT_SIZE_DATE[r.ticker]
        if not reason:
            s = submissions(r.cik)
            if not ((s.form == "10-K") & (s.filingDate >= "2019-01-01")).any():
                reason = "no 10-K (foreign filer)"
        rec = {**r._asdict(), "total_assets_usd": assets}
        (dropped.append({**rec, "reason": reason}) if reason else keep.append(rec))

    out = pd.DataFrame(keep)
    out.insert(0, "rank", range(1, len(out) + 1))
    out["public_float_bn"] = (out.public_float_usd / 1e9).round(1)
    out.to_csv(INTERIM / "sample_firms.csv", index=False)
    (HERE.parent / "output").mkdir(exist_ok=True)
    out.to_csv(HERE.parent / "output" / "sample_firms.csv", index=False)
    pd.DataFrame(dropped).to_csv(HERE.parent / "output" / "sample_dropped.csv", index=False)

    print(out[["rank", "ticker", "name", "float_date", "public_float_bn"]].to_string(index=False))
    if dropped:
        print("\nDropped (check these):")
        for d in dropped:
            print(f"  {d['ticker']:6s} {d['name'][:35]:35s} ${d['public_float_usd'] / 1e9:,.0f}bn  -> {d['reason']}")
    if len(out) < N_FIRMS:
        print(f"\nOnly {len(out)} firms passed; raise CANDIDATES_CHECKED.")


if __name__ == "__main__":
    main()
