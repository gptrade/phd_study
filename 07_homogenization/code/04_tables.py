"""Journal-style tables for the homogenization study (Stage A, 20 firms).

    python 07_homogenization/code/04_tables.py --vocab adj

Table 1  Descriptive statistics by document type
Table 2  Pre/post ChatGPT: m = b * post + log words + firm FE + document-type FE
         (2) adds a linear time trend, so a change that only continues an
         earlier trend is not counted
Table 3  Difference-in-differences: m = b * post x high AI exposure + log words
         + firm FE + six-month-bin FE + document-type FE; (2) adds a linear trend
         for high-exposure firms (group-specific trends). Babina et al. exposure,
         above-median of 17 firms.
Table 4  AI share within firms: m = b * AI share (pp) + log words + firm FE
         + bin FE + document-type FE; out-of-sample documents only (documents used
         to build the AI score's reference corpora are excluded, their score is
         biased toward zero).

post = filed on or after 30 Nov 2022. Measures in percent. Standard errors
clustered by firm in parentheses; wild cluster bootstrap p-values (999 draws) in
brackets; stars from the wild bootstrap: * 10%, ** 5%, *** 1%.

Writes 07_homogenization/output/tables/table{1..4}.md, .tex, .csv and tables.md (all four).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from common.config import CHATGPT_RELEASE, PROCESSED  # noqa: E402
from common.inference import wild_p  # noqa: E402

OUT = HERE.parent / "output" / "tables"
MEASURES = {"peer_sim": "Peer similarity", "own_sim": "Own-past similarity",
            "boilerplate": "Boilerplate", "specificity": "Specificity"}
T0 = pd.Timestamp(CHATGPT_RELEASE)
NOTE = ("Standard errors clustered by firm in parentheses; wild cluster bootstrap p-values "
        "(999 draws, Rademacher) in brackets; * p<0.10, ** p<0.05, *** p<0.01 (wild bootstrap). "
        "Measures in percent. Post = filed on or after 30 Nov 2022.")


def load(vocab: str) -> pd.DataFrame:
    h = pd.read_parquet(PROCESSED / "homogenization.parquet")
    sc = pd.read_parquet(PROCESSED / f"ai_score_{vocab}.parquet")[["accession", "alpha", "in_sample"]]
    exp = pd.read_csv(PROCESSED / "ai_exposure.csv")
    exp = exp.rename(columns={exp.columns[0]: "ticker"})[["ticker", "ai_share_pre"]]
    exp["high"] = (exp.ai_share_pre > exp.ai_share_pre.median()).astype(float).where(exp.ai_share_pre.notna())
    d = h.merge(sc, on="accession", how="left").merge(exp[["ticker", "high"]], on="ticker", how="left")
    fd = pd.to_datetime(d.filing_date)
    d["post"] = (fd >= T0).astype(float)
    d["ev"] = np.floor((fd - T0).dt.days / (365.25 / 2)).astype(int)
    d["t"] = (fd - T0).dt.days / 365.25                      # years from ChatGPT's release
    d["post_x_high"] = d.post * d.high
    d["high_x_t"] = d.high * d.t
    d["ai_pp"] = 100 * d.alpha
    d["log_words"] = np.log1p(d.n_prose_words)
    for m in MEASURES:
        d[m] = 100 * d[m]
    return d


def stars(p: float) -> str:
    return "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.10 else ""


def estimate(d, y, x, rhs, draws):
    """OLS with firm-clustered SE and a wild bootstrap p for x."""
    cols = list({y, x, "ticker", "doc_type", "ev", "log_words", "t", "high_x_t"})
    s = d[[c for c in cols if c in d]].dropna(subset=[y, x, "log_words"])
    r = smf.ols(f"{y} ~ {x} + {rhs}", s).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(s.ticker)[0]})
    j = r.model.exog_names.index(x)
    pw = wild_p(r.model.exog, r.model.endog, pd.factorize(s.ticker)[0], j, draws)
    return {"b": r.params[x], "se": r.bse[x], "p_wild": pw, "n": int(r.nobs),
            "firms": s.ticker.nunique(), "r2": r.rsquared, "mean_y": s[y].mean()}


def regression_table(d, x, label, specs, draws, extra_rows):
    """specs: list of (column suffix, rhs). Returns long results and a display frame."""
    res, disp = [], {}
    for m, name in MEASURES.items():
        if d[m].notna().sum() == 0:
            continue
        for suffix, rhs in specs:
            r = estimate(d, m, x, rhs, draws)
            col = f"{name} {suffix}".strip()
            res.append({"measure": m, "spec": suffix, **r})
            disp[col] = [f"{r['b']:.3f}{stars(r['p_wild'])}", f"({r['se']:.3f})", f"[{r['p_wild']:.3f}]",
                         *[v for v in extra_rows[suffix]], f"{r['mean_y']:.2f}", f"{r['r2']:.3f}",
                         f"{r['n']:,}", str(r["firms"])]
    rows = [label, "", ""] + EXTRA_NAMES + ["Mean of dependent variable", "R-squared", "Observations", "Firms"]
    return pd.DataFrame(res), pd.DataFrame(disp, index=rows)


EXTRA_NAMES = ["Firm FE", "Document-type FE", "Time FE (six-month bins)", "Linear time trend",
               "High-exposure linear trend"]


def fe_rows(firm, doc, time, trend, htrend):
    yes = lambda b: "Yes" if b else "No"  # noqa: E731
    return [yes(firm), yes(doc), yes(time), yes(trend), yes(htrend)]


def to_md(df: pd.DataFrame, index: bool) -> str:
    """Markdown pipe table without the optional 'tabulate' package."""
    cols = ([""] if index else []) + [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for ix, row in df.iterrows():
        cells = ([str(ix)] if index else []) + [str(v) for v in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def write(df: pd.DataFrame, name: str, title: str, note: str, index=True):
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / f"{name}.csv", index=index)
    md = f"**{title}**\n\n" + to_md(df, index) + f"\n\n*{note}*\n"
    (OUT / f"{name}.md").write_text(md)
    tex = df.to_latex(index=index, escape=True, column_format="l" + "c" * df.shape[1])
    (OUT / f"{name}.tex").write_text(f"% {title}\n{tex}\n% {note}\n")
    return md


def table1(d) -> pd.DataFrame:
    rows = []
    vars_ = {**MEASURES, "ai_pp": "AI share (pp)", "n_prose_words": "Narrative words"}
    for dt, g in d.groupby("doc_type"):
        for v, name in vars_.items():
            x = g[v].dropna()
            rows.append({"Document": dt, "Variable": name, "N": len(x), "Mean": x.mean(), "SD": x.std(),
                         "P25": x.quantile(.25), "Median": x.median(), "P75": x.quantile(.75)})
    t = pd.DataFrame(rows)
    num = ["Mean", "SD", "P25", "Median", "P75"]
    t[num] = t[num].map(lambda v: f"{v:,.0f}" if abs(v) >= 100 else f"{v:.2f}")
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vocab", default="adj")
    ap.add_argument("--draws", type=int, default=999)
    args = ap.parse_args()
    d = load(args.vocab)
    print(f"{len(d):,} documents, {d.ticker.nunique()} firms; {int(d.high.notna().groupby(d.ticker).first().sum())} with exposure")
    out = []

    t1 = table1(d)
    out.append(write(t1, "table1", "Table 1. Descriptive statistics by document type",
                     "Measures in percent of narrative text; AI share = Liang et al. (2024) estimate, adjective vocabulary.",
                     index=False))
    print("Table 1 done", flush=True)

    base = "log_words + C(ticker) + C(doc_type)"
    specs2 = [("(1)", base), ("(2)", base + " + t")]
    extra2 = {"(1)": fe_rows(1, 1, 0, 0, 0), "(2)": fe_rows(1, 1, 0, 1, 0)}
    r2, t2 = regression_table(d, "post", "Post ChatGPT", specs2, args.draws, extra2)
    out.append(write(t2, "table2", "Table 2. Disclosure measures before and after ChatGPT", NOTE))
    print("Table 2 done", flush=True)

    dd = d[d.high.notna()]
    fe3 = "log_words + C(ticker) + C(doc_type) + C(ev)"
    specs3 = [("(1)", fe3), ("(2)", fe3 + " + high_x_t")]
    extra3 = {"(1)": fe_rows(1, 1, 1, 0, 0), "(2)": fe_rows(1, 1, 1, 0, 1)}
    r3, t3 = regression_table(dd, "post_x_high", "Post x High AI exposure", specs3, args.draws, extra3)
    out.append(write(t3, "table3", "Table 3. Difference-in-differences: high vs low AI exposure (Babina et al. 2024)",
                     NOTE + " High AI exposure = above-median pre-ChatGPT share of AI-skilled employees (17 firms, 8 high)."))
    print("Table 3 done", flush=True)

    do = d[d.in_sample.eq(False)]
    specs4 = [("", fe3)]
    extra4 = {"": fe_rows(1, 1, 1, 0, 0)}
    r4, t4 = regression_table(do, "ai_pp", "AI share (pp)", specs4, args.draws, extra4)
    out.append(write(t4, "table4", "Table 4. AI share and disclosure measures within firms",
                     NOTE + " Out-of-sample documents only (documents used to build the reference corpora excluded)."))
    print("Table 4 done", flush=True)

    pd.concat([r2.assign(table=2), r3.assign(table=3), r4.assign(table=4)]).round(5).to_csv(OUT / "all_estimates.csv", index=False)
    (OUT / "tables.md").write_text("\n\n".join(out))
    print("\n" + "\n\n".join(out[1:]))
    print(f"\nSaved {OUT}/ (table1-4 as .md, .tex, .csv; tables.md has all four)")


if __name__ == "__main__":
    main()
