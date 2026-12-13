"""Inference with few clusters (20 firms in Stage A).

cluster_t: OLS coefficient and its firm-clustered t (CR1, as statsmodels).
wild_p:    wild cluster bootstrap-t p-value, null imposed, Rademacher weights
           (Cameron, Gelbach and Miller 2008). Use it when clusters are < ~40.
"""
from __future__ import annotations

import numpy as np

from common.config import SEED


def cluster_t(X, y, cl, j, bread):
    """Coefficient j and its cluster-robust t (CR1 small-sample factor)."""
    b = bread @ (X.T @ y)
    u = y - X @ b
    a = X @ bread[:, j]
    n, k, g = X.shape[0], X.shape[1], cl.max() + 1
    s = np.bincount(cl, weights=a * u, minlength=g)
    v = (g / (g - 1)) * ((n - 1) / (n - k)) * (s ** 2).sum()
    return b[j], b[j] / np.sqrt(v)


def wild_p(X, y, cl, j, draws=999, seed=SEED):
    """Wild cluster bootstrap-t, null imposed, Rademacher weights."""
    bread = np.linalg.pinv(X.T @ X)
    _, t0 = cluster_t(X, y, cl, j, bread)
    Xr = np.delete(X, j, axis=1)
    br = np.linalg.lstsq(Xr, y, rcond=None)[0]
    fit, ur = Xr @ br, y - Xr @ br
    rng = np.random.default_rng(seed)
    g = cl.max() + 1
    ts = np.empty(draws)
    for i in range(draws):
        w = rng.choice([-1.0, 1.0], size=g)[cl]
        ts[i] = cluster_t(X, fit + ur * w, cl, j, bread)[1]
    return float(np.mean(np.abs(ts) >= abs(t0)))
