"""Step 1: select the 20 largest Nasdaq-listed US filers, measured BEFORE ChatGPT.

    python 02_data_collection/code/01_select_sample.py

Size = public float (dei:EntityPublicFloat) from the 10-K cover page, the last
value dated on or before SIZE_DATE (2022-11-30, ChatGPT's release). Ranking on
pre-treatment size avoids picking firms because of what happened afterwards.

Only firms that file 10-Ks (US domestic filers) are kept: foreign issuers such
as ASML or AstraZeneca file 20-F/6-K and have no 10-Q or 8-K earnings releases.

Outputs: data/interim/sample_firms.csv and a committed copy in
02_data_collection/output/sample_firms.csv (public data, safe to share).
"""
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from common.config import INTERIM, N_FIRMS, RAW, SIZE_DATE  # noqa: E402
from edgar import DATA_API, FILES, get_json, submissions  # noqa: E402

CACHE = RAW / "edgar" / "reference"


def nasdaq_firms() -> pd.DataFrame:
    j = get_json(FILES + "company_tickers_exchange.json", CACHE / "company_tickers_exchange.json")
    df = pd.DataFrame(j["data"], columns=j["fields"])
    df = df[df.exchange == "Nasdaq"]
    # one row per CIK (Alphabet has GOOGL and GOOG); keep the first ticker
    return df.groupby("cik", as_index=False).agg(name=("name", "first"), ticker=("ticker", "first"))


def public_float() -> pd.DataFrame:
    """Latest public float on or before SIZE_DATE. Float dates follow each firm's
    fiscal calendar, so all four 2022 instant frames are read."""
    rows = []
    for q in (1, 2, 3, 4):
        f = get_json(f"{DATA_API}api/xbrl/frames/dei/EntityPublicFloat/USD/CY2022Q{q}I.json",
                     CACHE / f"public_float_CY2022Q{q}I.json")
        rows += f["data"]
    df = pd.DataFrame(rows)[["cik", "entityName", "end", "val"]]
    df = df[df.end <= SIZE_DATE].sort_values("end").drop_duplicates("cik", keep="last")
    return df.rename(columns={"end": "float_date", "val": "public_float_usd"})


def files_10k(cik: int) -> bool:
    s = submissions(cik)
    return bool(((s.form == "10-K") & (s.filingDate >= "2019-01-01")).any())


def main():
    ranked = nasdaq_firms().merge(public_float(), on="cik").sort_values(
        "public_float_usd", ascending=False)
    keep, skipped = [], []
    for r in ranked.itertuples():
        if len(keep) == N_FIRMS:
            break
        (keep if files_10k(r.cik) else skipped).append(r)
    out = pd.DataFrame(keep).drop(columns=["Index"])
    out.insert(0, "rank", range(1, len(out) + 1))
    out["public_float_bn"] = (out.public_float_usd / 1e9).round(1)
    out.to_csv(INTERIM / "sample_firms.csv", index=False)
    (HERE.parent / "output").mkdir(exist_ok=True)
    out.drop(columns=["entityName"]).to_csv(HERE.parent / "output" / "sample_firms.csv", index=False)
    print(out[["rank", "ticker", "name", "float_date", "public_float_bn"]].to_string(index=False))
    if skipped:
        print("\nSkipped (no 10-K, likely foreign filers):", ", ".join(s.ticker for s in skipped))


if __name__ == "__main__":
    main()
