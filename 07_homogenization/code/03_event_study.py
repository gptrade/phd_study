"""Event study: did high-AI-exposure firms diverge from low-exposure firms, and when?

    python 07_homogenization/code/03_event_study.py

Event time is counted from ChatGPT's release (30 Nov 2022) in six-month bins by
filing date: bin -1 = Jun-Nov 2022 (last six months before), bin 0 = Dec 2022 -
May 2023, and so on. (Calendar half-years were wrong here: "2022H2" is mostly
pre-ChatGPT; referee review, 14 Dec 2026.)

1. Event study, for each measure:
     m = sum_k b_k * 1[bin = k] * high + log words + firm FE + bin FE + type FE
   b_k = high-minus-low gap in bin k (bin -1 omitted). Plotted relative to the
   AVERAGE pre-ChatGPT gap; intervals are for exactly that contrast
   (b_k - mean of pre b), from the firm-clustered covariance matrix.

2. Group means net of firm effects, by bin, for high and low exposure.

3. Tests:
   pre_F    joint F that all pre-ChatGPT gaps are equal (parallel pre-trends)
   DiD      post x high, bin FE, wild cluster bootstrap p
   vs_trend mean post gap minus a linear trend fitted on the PRE-period gaps only
            and projected forward (cf. Rambachan and Roth 2023): does the gap
            exceed what the earlier drift predicts? Cluster-based SE.
   17 firms, 8 high: read all intervals as indicative.

Writes 07_homogenization/output/event_study.csv, event_study_tests.csv, event_study.png
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from common.config import CHATGPT_RELEASE, PROCESSED  # noqa: E402
from common.inference import wild_p  # noqa: E402

OUT = HERE.parent / "output"
MEASURES = {"peer_sim": "Similarity to other firms", "own_sim": "Similarity to own prior year",
            "boilerplate": "Boilerplate share", "specificity": "Specificity share"}
T0 = pd.Timestamp(CHATGPT_RELEASE)
BIN_DAYS = 365.25 / 2
REF = -1


def bin_label(k: int) -> str:
    start = T0 + pd.Timedelta(days=k * BIN_DAYS)
    return f"{k:+d} ({start:%b %y})"


def load() -> pd.DataFrame:
    h = pd.read_parquet(PROCESSED / "homogenization.parquet")
    exp = pd.read_csv(PROCESSED / "ai_exposure.csv")
    exp = exp.rename(columns={exp.columns[0]: "ticker"})[["ticker", "ai_share_pre"]]
    exp["high"] = (exp.ai_share_pre > exp.ai_share_pre.median()).astype(float).where(exp.ai_share_pre.notna())
    d = h.merge(exp[["ticker", "high"]], on="ticker", how="left").dropna(subset=["high"])
    fd = pd.to_datetime(d.filing_date)
    d["ev"] = np.floor((fd - T0).dt.days / BIN_DAYS).astype(int)
    d["log_words"] = np.log1p(d.n_prose_words)
    for m in MEASURES:
        if m in d:
            d[m] = 100 * d[m]
    return d


def fit_event(d: pd.DataFrame, m: str):
    s = d[[m, "high", "ev", "ticker", "doc_type", "log_words"]].dropna().copy()
    bins = sorted(s.ev.unique())
    terms = {}
    for k in bins:
        if k == REF:
            continue
        name = f"g_{'m' if k < 0 else 'p'}{abs(k)}"
        s[name] = ((s.ev == k) & (s.high == 1)).astype(float)
        terms[k] = name
    f = f"{m} ~ {' + '.join(terms.values())} + log_words + C(ticker) + C(ev) + C(doc_type)"
    r = smf.ols(f, s).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(s.ticker)[0]})
    return r, terms, bins, s


def event_study(d: pd.DataFrame, m: str) -> tuple[pd.DataFrame, dict]:
    r, terms, bins, s = fit_event(d, m)
    names = list(terms.values())
    b = r.params[names].to_numpy()
    V = r.cov_params().loc[names, names].to_numpy()
    ks = [k for k in bins if k != REF]
    pre_idx = [i for i, k in enumerate(ks) if k < 0]
    post_idx = [i for i, k in enumerate(ks) if k >= 0]
    n_pre = len(pre_idx) + 1                                  # + the reference bin (b = 0)

    def contrast(c):
        c = np.asarray(c, float)
        return float(c @ b), float(np.sqrt(max(c @ V @ c, 0)))

    rows = []
    mean_pre = np.zeros(len(ks))
    mean_pre[pre_idx] = 1 / n_pre
    for k in bins:                                             # gap_k - mean of pre gaps
        c = -mean_pre.copy()
        if k != REF:
            c[ks.index(k)] += 1
        est, se = contrast(c)
        rows.append({"measure": m, "ev": k, "label": bin_label(k), "coef": est, "se": se,
                     "lo": est - 1.96 * se, "hi": est + 1.96 * se})

    tests = {"measure": m, "n": len(s), "pre_bins": n_pre, "post_bins": len(post_idx)}
    if pre_idx:
        w = r.wald_test(" , ".join(f"{names[i]} = 0" for i in pre_idx), scalar=True, use_f=True)
        tests.update(pre_F=float(w.statistic), pre_p=float(w.pvalue))
    # linear trend through the pre gaps (incl. reference 0), projected to post bins
    pre_k = np.array([REF] + [ks[i] for i in pre_idx], float)
    X = np.column_stack([np.ones_like(pre_k), pre_k])
    H = np.linalg.pinv(X)                                      # 2 x n_pre: pre gaps -> (level, slope)
    c = np.zeros(len(ks))
    for i in post_idx:
        c[i] += 1 / len(post_idx)                              # mean post gap
        proj = np.array([1.0, ks[i]]) @ H                      # projection weights on the pre gaps
        for j, pi in enumerate(pre_idx, start=1):              # column 0 is the reference bin (0)
            c[pi] -= proj[j] / len(post_idx)
    est, se = contrast(c)
    tests.update(vs_trend=est, vs_trend_se=se,
                 vs_trend_p=float(2 * stats.t.sf(abs(est / se), s.ticker.nunique() - 1)) if se > 0 else np.nan,
                 pre_slope_per_bin=float((H @ np.r_[0.0, b[pre_idx]])[1]))
    c = np.zeros(len(ks))
    c[post_idx] = 1 / len(post_idx)
    c[pre_idx] -= 1 / n_pre
    est, se = contrast(c)
    tests.update(post_minus_pre=est, post_minus_pre_se=se)
    return pd.DataFrame(rows), tests


def did_wild(d: pd.DataFrame, m: str, draws: int = 999) -> dict:
    s = d[[m, "high", "ev", "ticker", "doc_type", "log_words"]].dropna().copy()
    s["post_x_high"] = ((s.ev >= 0) & (s.high == 1)).astype(float)
    r = smf.ols(f"{m} ~ post_x_high + log_words + C(ticker) + C(ev) + C(doc_type)", s).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(s.ticker)[0]})
    j = r.model.exog_names.index("post_x_high")
    return {"did": r.params["post_x_high"], "did_se": r.bse["post_x_high"],
            "did_p_wild": wild_p(r.model.exog, r.model.endog, pd.factorize(s.ticker)[0], j, draws)}


def demeaned_means(d: pd.DataFrame, m: str) -> pd.DataFrame:
    s = d[[m, "ticker", "doc_type", "ev", "high"]].dropna().copy()
    s["dm"] = s[m] - s.groupby(["ticker", "doc_type"])[m].transform("mean")
    g = s.groupby(["ev", "high"]).dm.mean().unstack("high")
    g.columns = ["low" if c == 0 else "high" for c in g.columns]
    return g.reset_index().assign(measure=m)


def plot(es: pd.DataFrame, dm: pd.DataFrame, path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ms = [m for m in MEASURES if m in set(es.measure)]
    bins = sorted(set(dm.ev) | set(es.ev))
    fig, axes = plt.subplots(2, len(ms), figsize=(4.2 * len(ms), 6.8), squeeze=False)
    for j, m in enumerate(ms):
        a, e = dm[dm.measure == m], es[es.measure == m]
        ax, ax2 = axes[0, j], axes[1, j]
        ax.plot(a.ev, a["high"], marker="o", ms=3, color="#2B78D6", label="High AI exposure")
        ax.plot(a.ev, a["low"], marker="o", ms=3, color="#8A8A84", label="Low AI exposure")
        ax.axhline(0, color="#ccc", lw=0.8)
        ax.set_title(MEASURES[m], fontsize=10)
        ax2.axhline(0, color="#888", lw=0.8)
        ax2.errorbar(e.ev, e.coef, yerr=[e.coef - e.lo, e.hi - e.coef], fmt="o", ms=4,
                     color="#2B78D6", ecolor="#9cc0ea", capsize=2)
        for axx in (ax, ax2):
            axx.axvline(-0.5, color="grey", ls="--", lw=1)
            axx.grid(alpha=0.3)
            axx.set_xlim(min(bins) - 0.5, max(bins) + 0.5)
            axx.set_xticks(bins)
            axx.set_xticklabels([bin_label(k) for k in bins] if axx is ax2 else [], rotation=90, fontsize=7)
    axes[0, 0].set_ylabel("Deviation from firm mean (pp)")
    axes[1, 0].set_ylabel("High minus low, vs pre-ChatGPT average (pp)")
    axes[0, 0].legend(fontsize=8)
    fig.suptitle("Six-month bins from ChatGPT's release (30 Nov 2022): group means net of firm "
                 "effects (top); high-minus-low gap with 95% interval (bottom)", fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=150)


def main():
    d = load()
    print(f"{len(d):,} documents, {d.ticker.nunique()} firms with exposure "
          f"({int(d.groupby('ticker').high.first().sum())} high); bins {d.ev.min()} to {d.ev.max()}")
    ms = [m for m in MEASURES if m in d and d[m].notna().any()]
    es_parts, tests = [], []
    for m in ms:
        es_m, t = event_study(d, m)
        es_parts.append(es_m)
        tests.append({**t, **did_wild(d, m)})
    es = pd.concat(es_parts)
    dm = pd.concat([demeaned_means(d, m) for m in ms])
    tests = pd.DataFrame(tests)
    OUT.mkdir(exist_ok=True)
    es.round(4).to_csv(OUT / "event_study.csv", index=False)
    tests.round(4).to_csv(OUT / "event_study_tests.csv", index=False)
    plot(es, dm, OUT / "event_study.png")
    pd.set_option("display.width", 160)
    print("\nTests (pp; 17 firms, 8 high):")
    print("  pre_p      joint F test that pre-ChatGPT gaps are equal (small p = pre-trend)")
    print("  did        post x high, wild cluster bootstrap p")
    print("  vs_trend   mean post gap minus the pre-period linear trend projected forward\n")
    print(tests[["measure", "pre_F", "pre_p", "did", "did_p_wild", "vs_trend", "vs_trend_se", "vs_trend_p",
                 "pre_slope_per_bin"]].round(3).to_string(index=False))
    print(f"\nSaved {OUT / 'event_study.csv'}, event_study_tests.csv, event_study.png")


if __name__ == "__main__":
    main()
