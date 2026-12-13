"""Offline tests for the WRDS scripts: a fake connection answers the SQL.

Run:  python -m pytest 02_data_collection/code/test_wrds.py -q
"""
import importlib.util
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


links_mod = load("wrds_links", "06_wrds_links.py")
dl = load("wrds_download", "07_wrds_download.py")
io = load("wrds_io", "wrds_io.py")


class FakeDB:
    """Answers the SQL the scripts send. Tables in `missing` raise like a missing
    permission; columns in `bad_cols` are absent from the catalogue (renamed)."""
    def __init__(self, tables, missing=(), bad_cols=()):
        self.tables, self.missing, self.bad_cols = tables, set(missing), set(bad_cols)
        self.sql = []

    @staticmethod
    def _type(col):
        if col.endswith("tims"):
            return "time without time zone"
        return "date" if re.search(r"(dt|date|dats|pends|statpers)$", col) else "text"

    def raw_sql(self, sql, date_cols=None, params=None):
        self.sql.append(sql)
        if "information_schema.columns" in sql:
            schema, name = re.findall(r"'([^']+)'", sql)[:2]
            t = f"{schema}.{name}"
            if t in self.missing or t not in self.tables:
                return pd.DataFrame({"column_name": [], "data_type": []})
            cols = [c for c in self.tables[t].columns if c not in self.bad_cols]
            return pd.DataFrame({"column_name": cols, "data_type": [self._type(c) for c in cols]})
        t = re.search(r"from\s+([\w.]+)", sql).group(1)
        if t in self.missing or t not in self.tables:
            raise Exception(f'relation "{t}" does not exist')
        sel = re.search(r"select\s+(.*?)\s+from", sql, re.S).group(1)
        if sel.strip() == "1 as ok":
            return pd.DataFrame({"ok": [1]})
        df = self.tables[t]
        out = {}
        for item in [x.strip() for x in sel.split(",")]:
            m = re.match(r"(\w+)(::text)?(?:\s+as\s+(\w+))?$", item)
            src, cast, alias = m.group(1), m.group(2), m.group(3) or m.group(1)
            if src in self.bad_cols or src not in df:
                raise Exception(f'column "{src}" does not exist')
            out[alias] = df[src].astype(str).where(df[src].notna(), None) if cast else df[src]
        return pd.DataFrame(out)

    def close(self):
        pass


def sample():
    return pd.DataFrame({"rank": [1, 2, None], "cik": [320193, 789019, 104169],
                         "ticker": ["AAPL", "MSFT", "WMT"], "name": ["Apple", "Microsoft", None],
                         "gvkey": ["001690", "099999", None],
                         "cik10": ["0000320193", "0000789019", "0000104169"]})


def test_gvkey_check_confirms_and_corrects():
    comp = pd.DataFrame({"gvkey": ["001690", "012141", "011259"],
                         "cik": ["0000320193", "0000789019", "0000104169"],
                         "conm": ["APPLE INC", "MICROSOFT CORP", "WALMART INC"],
                         "tic": ["AAPL", "MSFT", "WMT"]})
    out = links_mod.check_gvkeys(FakeDB({"comp.company": comp}), sample())
    r = out.set_index("ticker")
    assert r.loc["AAPL", "gvkey_confirmed"] and r.loc["AAPL", "gvkey"] == "001690"
    assert not r.loc["MSFT", "gvkey_confirmed"] and r.loc["MSFT", "gvkey"] == "012141"
    assert r.loc["WMT", "gvkey"] == "011259"


def test_permno_link_on_size_date_prefers_primary():
    s = sample().assign(gvkey=["001690", "012141", "011259"])
    link = pd.DataFrame({
        "gvkey": ["001690", "012141", "012141", "011259"],
        "lpermno": [14593, 10107, 99999, 55976],
        "linktype": ["LC", "LC", "LU", "LU"], "linkprim": ["P", "C", "P", "P"],
        "linkdt": ["1980-12-12", "1986-03-13", "1986-03-13", "1972-08-25"],
        "linkenddt": [None, None, "2020-01-01", None]})   # MSFT's P link ended before 2022
    out = links_mod.add_permno(FakeDB({"crsp.ccmxpf_lnkhist": link}), s).set_index("ticker")
    assert out.loc["AAPL", "permno"] == 14593
    assert out.loc["MSFT", "permno"] == 10107


def test_exchange_ciz_and_legacy():
    s = sample().assign(permno=pd.array([14593, 10107, 55976], dtype="Int64"))
    ciz = pd.DataFrame({"permno": [14593, 10107, 55976], "start": ["2000-01-01"] * 3,
                        "end_": ["2099-12-31"] * 3, "primaryexch": ["Q", "Q", "N"]})
    out = links_mod.add_exchange(FakeDB({"crsp.stksecurityinfohist": ciz}), s).set_index("ticker")
    assert out.loc["AAPL", "nasdaq_on_size_date"] and out.loc["WMT", "exchange"] == "NYSE"
    legacy = pd.DataFrame({"permno": [14593, 10107, 55976], "start": ["2000-01-01"] * 3,
                           "end_": ["2099-12-31"] * 3, "exchcd": [3, 3, 1]})
    out = links_mod.add_exchange(FakeDB({"crsp.stocknames": legacy}), s).set_index("ticker")
    assert out.loc["MSFT", "exchange"] == "Nasdaq" and not out.loc["WMT", "nasdaq_on_size_date"]


def test_ibes_link_falls_back_to_old_table_and_best_score():
    s = sample().assign(permno=pd.array([14593, 10107, 55976], dtype="Int64"))
    ib = pd.DataFrame({"ticker": ["AAPL", "XAPL", "MSFT"], "permno": [14593, 14593, 10107],
                       "sdate": ["1990-01-01"] * 3, "edate": ["2099-12-31"] * 3, "score": [1, 4, 1]})
    out = links_mod.add_ibes(FakeDB({"wrdsapps.ibcrsphist": ib}), s).set_index("ticker")
    assert out.loc["AAPL", "ibes_ticker"] == "AAPL" and out.loc["MSFT", "ibes_ticker"] == "MSFT"


def test_crsp_daily_ciz_renames_and_skips_missing_column():
    links = pd.DataFrame({"permno": [14593]})
    dsf = pd.DataFrame({"permno": [14593], "dlycaldt": ["2023-01-03"], "dlyret": [0.01],
                        "dlyretx": [0.01], "dlyprc": [125.0], "dlyvol": [1e6], "shrout": [1.6e7],
                        "dlycap": [2e9]})
    db = FakeDB({"crsp.dsf_v2": dsf}, bad_cols={"dlycap"})
    df, note = dl.crsp_daily(db, links)
    assert {"date", "ret", "prc", "vol"} <= set(df.columns) and "dlycap" in note
    assert "mktcap_k" not in df.columns
    assert pd.api.types.is_datetime64_any_dtype(df["date"])


def test_crsp_daily_legacy_absolute_price():
    links = pd.DataFrame({"permno": [14593]})
    dsf = pd.DataFrame({"permno": [14593], "date": ["2019-01-02"], "ret": [0.0], "retx": [0.0],
                        "prc": [-39.5], "vol": [1.0], "shrout": [1.0]})
    df, _ = dl.crsp_daily(FakeDB({"crsp.dsf": dsf}), links)
    assert df["prc"].iloc[0] == 39.5 and df["source_table"].iloc[0] == "crsp.dsf"


def test_sql_list_quotes_and_skips_missing():
    assert io.sql_list(["001690", None, "012141"]) == "('001690','012141')"
    assert io.sql_list([]) == "(NULL)"


def test_dates_are_fetched_as_text_and_times_stay_text():
    links = pd.DataFrame({"ibes_ticker": ["AAPL"]})
    act = pd.DataFrame({"ticker": ["AAPL"], "pends": ["2023-09-30"], "pdicity": ["QTR"],
                        "anndats": ["2023-11-02"], "anntims": ["16:30:00"], "value": [1.46],
                        "measure": ["EPS"], "curr_act": ["USD"]})
    db = FakeDB({"ibes.actu_epsus": act})
    df, note = dl.ibes_actuals(db, links)
    sent = [q for q in db.sql if "from ibes.actu_epsus where" in q][0]
    assert "pends::text" in sent and "anndats::text" in sent
    assert pd.api.types.is_datetime64_any_dtype(df["anndats"])
    assert df["anntims"].iloc[0] == "16:30:00" and note == ""


def test_link_queries_send_dates_as_text():
    s = sample().assign(gvkey=["001690", "012141", "011259"])
    link = pd.DataFrame({"gvkey": ["001690"], "lpermno": [14593], "linktype": ["LC"],
                         "linkprim": ["P"], "linkdt": ["1980-12-12"], "linkenddt": [None]})
    db = FakeDB({"crsp.ccmxpf_lnkhist": link})
    out = links_mod.add_permno(db, s).set_index("ticker")
    assert "linkdt::text" in db.sql[-1] and out.loc["AAPL", "permno"] == 14593
