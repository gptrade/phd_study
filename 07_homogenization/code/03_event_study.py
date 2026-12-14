"""Event study: did high-AI-exposure firms diverge from low-exposure firms, and when?

    python 07_homogenization/code/03_event_study.py

The pre/post test (02_tests.py, P) cannot tell a ChatGPT effect from a trend that
started earlier, and the half-year chart mixes firms with different filing
calendars. This script answers both:

1. Event study, for each measure:
     m = sum_k b_k * 1[half-year = k] * high exposure + log words
         + firm FE + half-year FE + document-type FE
   b_k = high-minus-low gap in half-year k, estimated against 2022H1 and then
   re-expressed relative to the AVERAGE pre-ChatGPT gap (2019H1-2022H1), so one
   unusual reference half-year cannot shift the picture. Flat b_k before 2022H2 =
   parallel pre-trends; a shift after = the DiD effect, and when it starts.
   95% intervals from firm-clustered errors of each b_k (17 firms: indicative).

2. Group means net of firm effects: each measure minus the firm's own average,
   averaged by half-year for high- and low-exposure firms. This removes the
   10-K zigzag (December vs June/September year-ends) and shows the raw DiD.

3. Pre-trend tests: a joint F test that all pre-ChatGPT gaps are equal, and the
   DiD re-estimated with a high-exposure-specific linear time trend, so a gap
   that only continues an earlier drift is not counted as a ChatGPT effect.

Writes 07_homogenization/output/event_study.csv, event_study_tests.csv, event_study.png
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from common.config import PROCESSED  # noqa: E402
from common.inference import wild_p  # noqa: E402

OUT = HERE.parent / "output"
MEASURES = {"peer_sim": "Similarity to other firms", "own_sim": "Similarity to own prior year",
            "boilerplate": "Boilerplate share", "specificity": "Specificity share"}
REF = "2022H1"
PRE_TESTS: dict = {}


def trend_robust_did(d: pd.DataFrame, m: str, draws: int = 999) -> list[dict]:
    """DiD with and without a high-exposure-specific linear time trend.

    (1) m = b * post x high + FE                      (as 02_tests.py B, half-year FE)
    (2) m = b * post x high + c * high x t + FE       t = half-years since 2019H1
    (2) asks whether the post-ChatGPT gap exceeds what a linear continuation of
    the pre-existing high-vs-low drift would give. Wild cluster bootstrap p."""
    s = d[[m, "high", "half", "ticker", "doc_type", "log_words"]].dropna().copy()
    order = {h: i for i, h in enumerate(sorted(s.half.unique()))}
    s["t"] = s.half.map(order).astype(float)
    s["post_x_high"] = ((s.half >= "2022H2") & (s.high == 1)).astype(float)
    s["high_x_t"] = s.high * s.t
    out = []
    for label, extra in (("DiD", ""), ("DiD + linear trend", " + high_x_t")):
        f = f"{m} ~ post_x_high{extra} + log_words + C(ticker) + C(half) + C(doc_type)"
        r = smf.ols(f, s).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(s.ticker)[0]})
        j = r.model.exog_names.index("post_x_high")
        out.append({"measure": m, "spec": label, "coef": r.params["post_x_high"],
                    "se_cluster": r.bse["post_x_high"],
                    "p_wild": wild_p(r.model.exog, r.model.endog, pd.factorize(s.ticker)[0], j, draws),
                    "trend_per_half": r.params.get("high_x_t", np.nan), "n": len(s)})
    return out


def load() -> pd.DataFrame:
    h = pd.read_parquet(PROCESSED / "homogenization.parquet")
    exp = pd.read_csv(PROCESSED / "ai_exposure.csv")
    exp = exp.rename(columns={exp.columns[0]: "ticker"})[["ticker", "ai_share_pre"]]
    exp["high"] = (exp.ai_share_pre > exp.ai_share_pre.median()).astype(float).where(exp.ai_share_pre.notna())
    d = h.merge(exp[["ticker", "high"]], on="ticker", how="left").dropna(subset=["high"])
    fd = pd.to_datetime(d.filing_date)
    d["half"] = fd.dt.year.astype(str) + np.where(fd.dt.month <= 6, "H1", "H2")
    d["log_words"] = np.log1p(d.n_prose_words)
    for m in MEASURES:
        if m in d:
            d[m] = 100 * d[m]
    return d


def event_study(d: pd.DataFrame, m: str) -> pd.DataFrame:
    s = d[[m, "high", "half", "ticker", "doc_type", "log_words"]].dropna().copy()
    halves = sorted(s.half.unique())
    terms = []
    for k in halves:
        if k == REF:
            continue
        name = f"h_{k}"
        s[name] = ((s.half == k) & (s.high == 1)).astype(float)
        terms.append(name)
    f = f"{m} ~ {' + '.join(terms)} + log_words + C(ticker) + C(half) + C(doc_type)"
    r = smf.ols(f, s).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(s.ticker)[0]})
    pre_terms = [t for t in terms if t[2:] < "2022H2"]
    if pre_terms:   # joint Wald test that all pre-ChatGPT gaps equal the reference gap
        w = r.wald_test(" , ".join(f"{t} = 0" for t in pre_terms), scalar=True, use_f=True)
        PRE_TESTS[m] = (float(w.statistic), float(w.pvalue), len(pre_terms))
    rows = [{"measure": m, "half": REF, "coef": 0.0, "se": 0.0}]
    for t in terms:
        rows.append({"measure": m, "half": t[2:], "coef": r.params[t], "se": r.bse[t]})
    out = pd.DataFrame(rows).sort_values("half")
    # Express gaps relative to the AVERAGE pre-ChatGPT gap rather than one half-year:
    # a single reference period that happens to be unusual shifts every coefficient.
    pre_mean = out.loc[out.half < "2022H2", "coef"].mean()
    out["coef"] = out.coef - pre_mean
    out["lo"], out["hi"] = out.coef - 1.96 * out.se, out.coef + 1.96 * out.se
    return out


def demeaned_means(d: pd.DataFrame, m: str) -> pd.DataFrame:
    s = d[[m, "ticker", "doc_type", "half", "high"]].dropna().copy()
    s["dm"] = s[m] - s.groupby(["ticker", "doc_type"])[m].transform("mean")
    g = s.groupby(["half", "high"]).dm.mean().unstack("high")
    g.columns = ["low" if c == 0 else "high" for c in g.columns]
    return g.reset_index().assign(measure=m)


def plot(es: pd.DataFrame, dm: pd.DataFrame, path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ms = [m for m in MEASURES if m in set(es.measure)]
    halves = sorted(set(dm.half) | set(es.half))           # one calendar for every panel
    pos = {h: i for i, h in enumerate(halves)}
    cut = pos["2022H2"] - 0.5 if "2022H2" in pos else None
    fig, axes = plt.subplots(2, len(ms), figsize=(4.2 * len(ms), 6.6), squeeze=False)
    for j, m in enumerate(ms):
        a = dm[dm.measure == m].sort_values("half")
        e = es[es.measure == m].sort_values("half")
        ax, ax2 = axes[0, j], axes[1, j]
        xa = a.half.map(pos)
        ax.plot(xa, a["high"], marker="o", ms=3, color="#2B78D6", label="High AI exposure")
        ax.plot(xa, a["low"], marker="o", ms=3, color="#8A8A84", label="Low AI exposure")
        ax.axhline(0, color="#ccc", lw=0.8)
        ax.set_title(MEASURES[m], fontsize=10)
        xe = e.half.map(pos)
        ax2.axhline(0, color="#888", lw=0.8)
        ax2.errorbar(xe, e.coef, yerr=[e.coef - e.lo, e.hi - e.coef], fmt="o", ms=4,
                     color="#2B78D6", ecolor="#9cc0ea", capsize=2)
        for axx in (ax, ax2):
            if cut is not None:
                axx.axvline(cut, color="grey", ls="--", lw=1)
            axx.grid(alpha=0.3)
            axx.set_xlim(-0.5, len(halves) - 0.5)
            axx.set_xticks(range(len(halves)))
            axx.set_xticklabels(halves if axx is ax2 else [], rotation=90, fontsize=7)
    axes[0, 0].set_ylabel("Deviation from firm mean (pp)")
    axes[1, 0].set_ylabel("High minus low, vs pre-ChatGPT average (pp)")
    axes[0, 0].legend(fontsize=8)
    fig.suptitle("Homogenization by AI exposure: group means net of firm effects (top), "
                 "event-study gap with 95% interval (bottom)", fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=150)


def main():
    d = load()
    print(f"{len(d):,} documents, {d.ticker.nunique()} firms with exposure "
          f"({int(d.groupby('ticker').high.first().sum())} high)")
    es = pd.concat([event_study(d, m) for m in MEASURES if m in d and d[m].notna().any()])
    dm = pd.concat([demeaned_means(d, m) for m in MEASURES if m in d and d[m].notna().any()])
    OUT.mkdir(exist_ok=True)
    es.round(4).to_csv(OUT / "event_study.csv", index=False)
    plot(es, dm, OUT / "event_study.png")
    pre = es[es.half < "2022H2"]
    post = es[es.half >= "2022H2"]
    print("\nAverage high-minus-low gap, relative to the pre-ChatGPT average (pp):")
    print(pd.DataFrame({"pre (2019-2022H1)": pre.groupby("measure").coef.mean(),
                        "post (2022H2-)": post.groupby("measure").coef.mean()}).round(2).to_string())

    print("\nPre-trend test: all pre-ChatGPT gaps equal (joint F, firm-clustered):")
    for m, (f, p, k) in PRE_TESTS.items():
        print(f"  {m:12s} F = {f:5.2f}  p = {p:.3f}  ({k} restrictions)")

    print("\nDiD with and without a linear high-exposure trend (wild cluster bootstrap):")
    tr = pd.DataFrame([row for m in MEASURES if m in d and d[m].notna().any()
                       for row in trend_robust_did(d, m)])
    pre = pd.DataFrame([{"measure": m, "pre_F": v[0], "pre_p": v[1], "pre_k": v[2]} for m, v in PRE_TESTS.items()])
    tr = tr.merge(pre, on="measure", how="left")
    tr.round(4).to_csv(OUT / "event_study_tests.csv", index=False)
    print(tr[["measure", "spec", "coef", "se_cluster", "p_wild", "trend_per_half", "n"]].round(3).to_string(index=False))
    print(f"\nSaved {OUT / 'event_study.csv'}, event_study_tests.csv and event_study.png")


if __name__ == "__main__":
    main()
