"""Tests of the distributional estimator on simulated text with a known AI share.

    python -m pytest 04_ai_score/code
"""
import importlib.util
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
import wordfreq as wf  # noqa: E402

rng = np.random.default_rng(7)
COMMON = [f"common{w}" for w in "abcdefghij"]
HUMAN_W = [f"human{w}" for w in "abcdefghijklmnop"]
AI_W = [f"robot{w}" for w in "abcdefghijklmnop"]


def make(n, words, p_style=0.15):
    out = []
    for _ in range(n):
        toks = list(rng.choice(COMMON, 6))
        toks += [w for w in words if rng.random() < p_style]
        out.append(" ".join(toks).capitalize() + ".")
    return out


HUMAN, AI = make(3000, HUMAN_W), make(3000, AI_W)
TOK = wf.Tokenizer("content")
MODEL = wf.Model(wf.fit(TOK(HUMAN[:2000]), TOK(AI[:2000])))
LR_H, LR_A = MODEL.log_ratio(TOK(HUMAN[2000:])), MODEL.log_ratio(TOK(AI[2000:]))


def test_sentence_split():
    s = wf.sentences("Revenue grew 12% in the quarter. Margins rose as costs fell sharply. Short one.\nNext line has six words here.")
    assert s == ["Revenue grew 12% in the quarter.", "Margins rose as costs fell sharply.",
                 "Next line has six words here."]


def test_recovers_known_share():
    for a in [0.0, 0.1, 0.3, 0.6]:
        k = int(a * 800)
        lr = np.concatenate([LR_A[:k], LR_H[:800 - k]])
        assert abs(wf.mle_alpha(lr) - a) < 0.04, a


def test_edges_and_interval():
    assert wf.mle_alpha(LR_H[:500]) < 0.02
    assert wf.mle_alpha(LR_A[:500]) > 0.98
    lr = np.concatenate([LR_A[:150], LR_H[:850]])
    lo, hi = wf.bootstrap(lr, n=100)
    assert lo <= 0.15 <= hi and hi - lo < 0.1


def test_log_ratio_matches_definition():
    table = wf.fit(TOK(HUMAN[:2000]), TOK(AI[:2000]))
    s = TOK([AI[2500]])[0]
    manual = sum(np.log(q if w in s else 1 - q) - np.log(p if w in s else 1 - p)
                 for w, p, q in zip(table.word, table.p, table.q))
    assert abs(MODEL.log_ratio([s])[0] - manual) < 1e-9


def test_ai_typical_words_rank_first():
    table = wf.fit(TOK(HUMAN[:2000]), TOK(AI[:2000]))
    assert table.word.head(10).str.startswith("robot").all()
    assert table.word.tail(10).str.startswith("human").all()


def test_validation_simulation_passes():
    spec = importlib.util.spec_from_file_location(
        "syn", HERE.parents[1] / "05_score_validation" / "code" / "01_synthetic_mixtures.py")
    syn = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(syn)
    res = syn.simulate(LR_H, LR_A, alphas=[0.0, 0.05, 0.2], sizes=[200], reps=20)
    assert (res.bias.abs() < 0.03).all()


def test_cluster_bootstrap_wider_than_sentence_bootstrap_when_documents_differ():
    # documents differ in AI share (0% or 40%): sentence resampling understates uncertainty
    docs = [np.concatenate([LR_A[i * 8:(i * 8) + (8 if i % 2 else 0)], LR_H[i * 12:(i + 1) * 12]]) for i in range(40)]
    draws = wf.cluster_bootstrap(docs, n=200, seed=1)
    lo_c, hi_c = np.percentile(draws, [2.5, 97.5])
    lo_s, hi_s = wf.bootstrap(np.concatenate(docs), n=200, seed=1)
    assert (hi_c - lo_c) > (hi_s - lo_s)


def test_pre_post_detects_a_rise():
    import importlib.util
    import pandas as pd
    spec = importlib.util.spec_from_file_location(
        "pp", HERE.parents[1] / "06_adoption_descriptives" / "code" / "01_pre_post.py")
    pp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pp)
    lrs, rows = {}, []
    for i in range(60):
        post = i >= 30
        k = 4 if post else 0
        lrs[f"d{i}"] = np.concatenate([LR_A[i * 4:i * 4 + k], LR_H[i * 15:(i + 1) * 15]])
        rows.append({"accession": f"d{i}", "doc_type": "10-Q", "post": post, "in_sample": False,
                     "filing_date": "2024-05-01" if post else "2021-05-01"})
    res = pp.pre_post(pd.DataFrame(rows), lrs, draws=200)
    allrow = res[res.doc_type == "all"].iloc[0]
    assert allrow.alpha_pre < 0.02 and 0.15 < allrow.alpha_post < 0.30
    assert allrow.diff_lo > 0 and allrow.p_one_sided < 0.05
