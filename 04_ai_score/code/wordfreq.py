"""Distributional estimator of the share of AI-modified text (Liang et al. 2024,
"Monitoring AI-modified content at scale"; "Mapping the increasing use of LLMs
in scientific papers").

Unit: the sentence. For each word w in a vocabulary V:
    p_w = P(w occurs in a sentence | human-written)
    q_w = P(w occurs in a sentence | AI-written)
A sentence x has log-likelihood under each source
    log P(x) = sum_{w in V} [ 1(w in x) log p_w + 1(w not in x) log(1 - p_w) ]
and a group of sentences (a filing, a firm-quarter, a quarter across firms)
is a mixture with unknown AI share alpha:
    L(alpha) = sum_i log( (1 - alpha) P(x_i) + alpha Q(x_i) )
L is concave in alpha, so the maximiser on [0, 1] is found by bisection on
its derivative. Uncertainty: bootstrap over sentences.

Vocabulary: "adj" (adjectives; Liang et al.'s preferred choice), "adv",
"verb", or "content" (all alphabetic words except stop words). Word-type
tagging uses spaCy (en_core_web_sm); "content" needs no tagger.
"""
import math
import re
from collections import Counter

import numpy as np
import pandas as pd

SENT_SPLIT = re.compile(r"(?<=[.!?])[\"”’)]?\s+(?=[A-Z0-9\"“(])")
WORD = re.compile(r"[a-z]+(?:-[a-z]+)*")
MIN_SENT_WORDS = 6
STOP = set("""a about above after again against all also am an and any are as at be because been before being
below between both but by can could did do does doing down during each few for from further had has have having
he her here hers him his how i if in into is it its itself just me more most my no nor not now of off on once only
or other our ours out over own same she should so some such than that the their theirs them then there these they
this those through to too under until up very was we were what when where which while who whom why will with would
you your yours""".split())
POS_FOR = {"adj": {"ADJ"}, "adv": {"ADV"}, "verb": {"VERB"}}


def sentences(text: str) -> list[str]:
    out = []
    for line in (text or "").split("\n"):
        for s in SENT_SPLIT.split(line.strip()):
            if len(s.split()) >= MIN_SENT_WORDS:
                out.append(s)
    return out


class Tokenizer:
    """Turns sentences into sets of vocabulary-candidate words."""

    def __init__(self, vocab: str = "adj"):
        self.vocab = vocab
        self.nlp = None
        if vocab in POS_FOR:
            try:
                import spacy
                self.nlp = spacy.load("en_core_web_sm", disable=["parser", "ner", "lemmatizer"])
            except (ImportError, OSError) as e:
                raise SystemExit("Word-type tagging needs spaCy and its English model:\n"
                                 "    python -m pip install spacy\n"
                                 "    python -m spacy download en_core_web_sm\n"
                                 "or use --vocab content") from e

    def __call__(self, sents: list[str]) -> list[frozenset]:
        if self.nlp is None:
            return [frozenset(w for w in WORD.findall(s.lower()) if w not in STOP and len(w) > 2) for s in sents]
        keep = POS_FOR[self.vocab]
        return [frozenset(t.text.lower() for t in doc if t.pos_ in keep and WORD.fullmatch(t.text.lower()))
                for doc in self.nlp.pipe(sents, batch_size=256)]


def occurrence(token_sets: list[frozenset]) -> tuple[Counter, int]:
    c = Counter()
    for s in token_sets:
        c.update(s)
    return c, len(token_sets)


def fit(human: list[frozenset], ai: list[frozenset], min_count: int = 5, smooth: float = 1.0) -> pd.DataFrame:
    """Per-word occurrence probabilities in each corpus (add-`smooth` smoothing).
    Words occurring in fewer than `min_count` sentences in both corpora together
    are dropped."""
    ch, nh = occurrence(human)
    ca, na = occurrence(ai)
    words = [w for w in set(ch) | set(ca) if ch[w] + ca[w] >= min_count]
    df = pd.DataFrame({"word": words, "n_human": [ch[w] for w in words], "n_ai": [ca[w] for w in words]})
    df["p"] = (df.n_human + smooth) / (nh + 2 * smooth)
    df["q"] = (df.n_ai + smooth) / (na + 2 * smooth)
    df["log_ratio"] = np.log(df.q) - np.log(df.p)
    df.attrs.update(n_human_sentences=nh, n_ai_sentences=na)
    return df.sort_values("log_ratio", ascending=False).reset_index(drop=True)


class Model:
    def __init__(self, table: pd.DataFrame):
        self.words = dict(zip(table.word, range(len(table))))
        p, q = table.p.to_numpy(), table.q.to_numpy()
        self.on = np.log(q) - np.log(p) - (np.log1p(-q) - np.log1p(-p))  # gain in lq-lp when w occurs
        self.base = float(np.sum(np.log1p(-q) - np.log1p(-p)))             # lq-lp of a sentence with no V words

    def log_ratio(self, token_sets: list[frozenset]) -> np.ndarray:
        """log Q(x) - log P(x) for each sentence."""
        out = np.full(len(token_sets), self.base)
        for i, s in enumerate(token_sets):
            idx = [self.words[w] for w in s if w in self.words]
            if idx:
                out[i] += self.on[idx].sum()
        return out


def mle_alpha(log_ratio: np.ndarray, tol: float = 1e-6) -> float:
    """argmax_alpha sum log(1 - alpha + alpha * r_i), r_i = exp(log_ratio_i)."""
    if len(log_ratio) == 0:
        return float("nan")
    r = np.exp(np.clip(log_ratio, -50, 50))

    def grad(a):
        return np.sum((r - 1) / (1 - a + a * r))

    if grad(0.0) <= 0:
        return 0.0
    if grad(1.0) >= 0:
        return 1.0
    lo, hi = 0.0, 1.0
    while hi - lo > tol:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if grad(mid) > 0 else (lo, mid)
    return (lo + hi) / 2


def bootstrap(log_ratio: np.ndarray, n: int = 200, seed: int = 0) -> tuple[float, float]:
    """95% interval for alpha, resampling sentences."""
    if len(log_ratio) < 10:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    draws = [mle_alpha(log_ratio[rng.integers(0, len(log_ratio), len(log_ratio))]) for _ in range(n)]
    return float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))


def cluster_bootstrap(groups: list, n: int = 500, seed: int = 0, stat=None) -> np.ndarray:
    """Resample whole documents (lists of per-sentence log ratios) with
    replacement: sentences within a filing are not independent, so this is
    the honest interval for pooled estimates. Returns the n draws of alpha
    (or of stat(groups_resampled) if given)."""
    groups = [g for g in groups if len(g)]
    if len(groups) < 2:
        return np.array([])
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        pick = [groups[i] for i in rng.integers(0, len(groups), len(groups))]
        out.append(stat(pick) if stat else mle_alpha(np.concatenate(pick)))
    return np.array(out)


def stable_split(key: str, share: float, seed: int) -> bool:
    """Deterministic pseudo-random split (same on every computer)."""
    import hashlib
    u = int(hashlib.sha256(f"{seed}:{key}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return u < share


def is_nan(x) -> bool:
    return isinstance(x, float) and math.isnan(x)
