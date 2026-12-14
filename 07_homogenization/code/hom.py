"""Homogenization measures for disclosure text (RQ2).

prose(text)            narrative sentences only (table rows and headings dropped)
tfidf_vectors(...)     TF-IDF document vectors (vocabulary and IDF from all documents)
peer_similarity(...)   mean cosine to OTHER firms' documents of the same type, same quarter
own_past_similarity()  cosine to the same firm's same-type document about a year earlier
boilerplate(...)       Lang & Stice-Lawrence (2015): share of words in sentences that
                       contain a 4-gram common across firms (in 30%-75% of the
                       documents of that type and year)
specificity(...)       Hope, Hu & Lu (2016): share of words that are named entities
                       (people, places, organisations, products), dates, times,
                       amounts, percentages or numbers
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "04_ai_score" / "code"))
from wordfreq import STOP, WORD, sentences  # noqa: E402

TOKEN = re.compile(r"[A-Za-z]+(?:[-'][A-Za-z]+)*|\d[\d,.]*%?|\$")
SPECIFIC_ENTS = {"PERSON", "GPE", "LOC", "ORG", "PRODUCT", "FAC", "NORP", "EVENT", "LAW",
                 "DATE", "TIME", "MONEY", "PERCENT", "QUANTITY", "CARDINAL"}


# ---------------------------------------------------------------- text
def prose(text: str, min_alpha: float = 0.6) -> list[str]:
    """Sentences of at least 6 words where >= 60% of tokens are words, not numbers
    (drops table rows that the line-per-row text format keeps)."""
    out = []
    for s in sentences(text):
        toks = TOKEN.findall(s)
        if toks and sum(t[0].isalpha() for t in toks) / len(toks) >= min_alpha:
            out.append(s)
    return out


def content_words(s: str) -> list[str]:
    return [w for w in WORD.findall(s.lower()) if w not in STOP and len(w) > 2]


# ---------------------------------------------------------------- similarity
def tfidf_vectors(texts: list[str], fit_mask: np.ndarray | None = None, min_df: int = 3):
    """L2-normalised TF-IDF rows. Fitted on all documents by default: a vocabulary
    fixed on pre-ChatGPT text would make new post-ChatGPT wording invisible, which
    is exactly what AI-driven convergence would consist of. fit_mask restricts the
    fit for robustness checks."""
    if fit_mask is None:
        fit_mask = np.ones(len(texts), bool)
    from sklearn.feature_extraction.text import TfidfVectorizer
    vec = TfidfVectorizer(tokenizer=content_words, lowercase=False, token_pattern=None,
                          min_df=min_df, sublinear_tf=True)
    vec.fit([t for t, m in zip(texts, fit_mask) if m])
    return vec.transform(texts)          # rows are L2-normalised: dot product = cosine


def peer_similarity(meta: pd.DataFrame, X) -> pd.Series:
    """Mean cosine to other firms' documents of the same doc_type and calendar quarter."""
    out = pd.Series(np.nan, index=meta.index)
    pos = {ix: i for i, ix in enumerate(meta.index)}
    for _, g in meta.groupby(["doc_type", "quarter"]):
        if g.ticker.nunique() < 3:
            continue
        rows = [pos[i] for i in g.index]
        S = (X[rows] @ X[rows].T).toarray()
        tick = g.ticker.to_numpy()
        other = tick[:, None] != tick[None, :]
        out.loc[g.index] = (S * other).sum(1) / other.sum(1)
    return out


def own_past_similarity(meta: pd.DataFrame, X, lo: int = 330, hi: int = 400) -> pd.Series:
    """Cosine to the same firm's same-type document whose period ended 330-400 days earlier."""
    out = pd.Series(np.nan, index=meta.index)
    pos = {ix: i for i, ix in enumerate(meta.index)}
    pe = pd.to_datetime(meta.period_end)
    for _, g in meta.assign(pe=pe).groupby(["ticker", "doc_type"]):
        g = g.sort_values("pe")
        for ix, r in g.iterrows():
            gap = (r.pe - g.pe).dt.days
            prev = g[(gap >= lo) & (gap <= hi)]
            if len(prev):
                j = pos[prev.index[-1]]
                out.loc[ix] = X[pos[ix]].multiply(X[j]).sum()
    return out


# ---------------------------------------------------------------- boilerplate
def _tetragrams(words: list[str]) -> set:
    return {tuple(words[i:i + 4]) for i in range(len(words) - 3)}


def boilerplate(meta: pd.DataFrame, sents: pd.Series, lo: float = 0.30, hi: float = 0.75,
                min_docs: int = 10) -> pd.Series:
    """Lang & Stice-Lawrence (2015). Common 4-grams (stop words removed) are those
    in 30%-75% of documents of the same doc_type and calendar year; boilerplate =
    words in sentences containing one / all words. Groups with fewer than
    min_docs documents are left missing: with 6 documents, "30% of documents"
    means phrases shared by 2, and the share is not comparable (10-Ks filed in 2019)."""
    out = pd.Series(np.nan, index=meta.index)
    year = pd.to_datetime(meta.filing_date).dt.year
    for _, g in meta.assign(year=year).groupby(["doc_type", "year"]):
        if len(g) < min_docs:
            continue
        per_doc = {ix: [content_words(s) for s in sents[ix]] for ix in g.index}
        df = Counter()
        for ws in per_doc.values():
            df.update(set().union(*(_tetragrams(w) for w in ws)) if ws else set())
        n = len(g)
        common = {t for t, c in df.items() if lo * n <= c <= hi * n}
        for ix, ws in per_doc.items():
            tot = sum(len(w) for w in ws)
            if tot:
                out.loc[ix] = sum(len(w) for w in ws if _tetragrams(w) & common) / tot
    return out


# ---------------------------------------------------------------- specificity
def specificity(sents_by_doc: pd.Series, nlp, batch: int = 64) -> pd.Series:
    """Hope, Hu & Lu (2016): words inside specific entities / all words, prose only."""
    out = {}
    for ix, ss in sents_by_doc.items():
        n_words = spec = 0
        for doc in nlp.pipe(ss, batch_size=batch):
            n_words += sum(1 for t in doc if not t.is_punct and not t.is_space)
            spec += sum(1 for e in doc.ents if e.label_ in SPECIFIC_ENTS
                        for t in e if not t.is_punct)
        out[ix] = spec / n_words if n_words else np.nan
    return pd.Series(out)


def load_nlp():
    import spacy
    nlp = spacy.load("en_core_web_sm", disable=["parser", "lemmatizer"])
    nlp.max_length = 2_000_000
    return nlp
