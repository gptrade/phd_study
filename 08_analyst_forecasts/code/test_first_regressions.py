"""Offline tests for 01_first_regressions.py on synthetic panels with a known effect.

Run:  python -m pytest 08_analyst_forecasts/code/test_first_regressions.py -q
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("fr", HERE / "01_first_regressions.py")
fr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fr)


def synthetic(effect_ai=0.0, effect_did=0.0, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    quarters = pd.date_range("2019-02-01", "2026-08-01", freq="QS")
    for f in range(20):
        fe = rng.normal(0, 1)
        high = float(f % 2) if f < 17 else np.nan
        for q in quarters:
            post = q >= pd.Timestamp("2022-11-30")
            alpha = max(0, rng.normal(0.01 + 0.01 * post, 0.01))
            y = fe + effect_ai * 100 * alpha + effect_did * post * (high if high == high else 0) + rng.normal(0, 1)
            rows.append(dict(ticker=f"F{f}", doc_type="ER", filing_date=q, alpha=alpha,
                             high_ai_exposure=high, n_analysts_pre=20, disp_pre=0.001,
                             vol_pre=0.01, size=rng.normal(10, 1), mtb=rng.normal(5, 1),
                             lev=rng.uniform(0, .5), roa=rng.normal(.03, .01), loss=0.0,
                             disp_post=y / 100, ferr_post=y / 100, abs_rev=y / 100, rev_share=y / 100,
                             abs_car_m1p1=y / 100, abvol_0p1=y, vol_post=y / 100))
    return pd.DataFrame(rows)


def test_finds_planted_effects():
    d = fr.prepare(synthetic(effect_ai=0.5, effect_did=1.0), "ER")
    fe = " + C(ticker) + C(yq)"
    a = fr.run(d, "abvol", "ai_pp", fr.BASE, fe, draws=199)
    b = fr.run(d, "abvol", "post_x_high", fr.BASE, fe, draws=199)
    assert abs(a["coef"] - 0.5) < 0.15 and a["p_wild"] < 0.05
    assert abs(b["coef"] - 1.0) < 0.4 and b["p_wild"] < 0.05 and b["firms"] == 17


def test_no_effect_is_not_significant():
    d = fr.prepare(synthetic(seed=3), "ER")
    r = fr.run(d, "abvol", "ai_pp", fr.BASE, " + C(ticker) + C(yq)", draws=199)
    assert r["p_wild"] > 0.05


def test_cluster_t_matches_statsmodels():
    import statsmodels.formula.api as smf
    d = fr.prepare(synthetic(effect_ai=0.2), "ER").dropna(subset=["abvol", "ai_pp"])
    m = smf.ols("abvol ~ ai_pp + C(ticker)", d).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(d.ticker)[0]})
    X, y = m.model.exog, m.model.endog
    j = m.model.exog_names.index("ai_pp")
    b, t = fr.cluster_t(X, y, pd.factorize(d.ticker)[0], j, np.linalg.pinv(X.T @ X))
    assert abs(b - m.params["ai_pp"]) < 1e-9 and abs(t - m.tvalues["ai_pp"]) < 1e-6
