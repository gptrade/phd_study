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
