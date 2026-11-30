"""Step 1 of the AI score: cut pre-ChatGPT text into passages and split them.

    python 04_ai_score/code/01_make_passages.py

Only documents FILED BEFORE ChatGPT's release (CHATGPT_RELEASE) are used, so
every passage is human-written. Each passage is one or more consecutive
paragraphs, 120-350 words, from an MD&A (10-K, 10-Q) or an earnings release.
Lines that are mostly numbers or short headings are skipped, and legal
boilerplate (forward-looking-statement and safe-harbor language, non-GAAP
disclaimers, webcast notices) is dropped.

Whole documents (not passages) are assigned to one of three roles, so text
from one document never appears in two roles:
  human_ref   60%  word frequencies of human writing  (P in Liang et al.)
  ai_source   20%  passages an LLM rewrites to build the AI corpus  (Q)
  validation  20%  held out for the synthetic-mixture tests in 05_score_validation

Output: data/processed/passages.parquet
"""
import hashlib
import re
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from common.config import CHATGPT_RELEASE, PROCESSED, SEED  # noqa: E402

MIN_WORDS, MAX_WORDS = 120, 350
LINE_MIN_WORDS = 15            # shorter lines are headings or table remnants
MAX_DIGIT_SHARE = 0.15
# Legal and logistics boilerplate: near-identical across firms and years and
# written from legal templates, not drafted by management. Excluded from all
# roles (and later from scoring) so it cannot dilute either reference corpus.
BOILERPLATE = re.compile(
    r"forward.looking\s+statements?|safe\s+harbor|private\s+securities\s+litigation\s+reform"
    r"|webcast|conference\s+call|investor\s+relations\s+website|should\s+not\s+be\s+considered\s+(as\s+)?"
    r"(a\s+)?substitute|non-gaap\s+financial\s+measures?\s+(are|is)\s+not|about\s+[A-Z][\w&.,-]*(\s+[A-Z][\w&.,-]*)*\s*\n"
    r"|is\s+a\s+registered\s+trademark|all\s+rights\s+reserved|undertakes?\s+no\s+(obligation|duty)",
    re.I)


def is_boilerplate(passage: str) -> bool:
    return len(BOILERPLATE.findall(passage)) >= 2 or bool(
        re.search(r"undertakes?\s+no\s+(obligation|duty)|private\s+securities\s+litigation\s+reform", passage, re.I))


RECUR_NGRAM = 8          # word 8-grams
RECUR_SHARE = 0.95       # near-verbatim: >= 95% of a passage's 8-grams appear in another filing of the same firm
# (50% and 80% flagged ordinary MD&A, because next year's filing repeats this
#  year's figures as the comparison period; the Stage A distribution has a mass
#  at exactly 1.0 for 10-Q and ER: template text is copied verbatim)


def _shingles(text: str, n: int = RECUR_NGRAM) -> set:
    w = re.findall(r"[a-z0-9]+", text.lower())
    return {" ".join(w[i:i + n]) for i in range(max(len(w) - n + 1, 0))}


def recurrence_share(df: pd.DataFrame) -> pd.Series:
    """True if a passage is largely repeated in another filing of the same firm
    and document type (template text carried from quarter to quarter, e.g.
    non-GAAP explanations; Brown & Tucker 2011 'stickiness')."""
    share = pd.Series(0.0, index=df.index)
    for _, g in df.groupby(["cik", "doc_type"]):
        sh = {i: _shingles(t) for i, t in zip(g.index, g.text)}
        by_filing = {}
        for i, acc in zip(g.index, g.accession):
            by_filing.setdefault(acc, set()).update(sh[i])
        for i, acc in zip(g.index, g.accession):
            if not sh[i]:
                continue
            others = set().union(*(s for a, s in by_filing.items() if a != acc)) if len(by_filing) > 1 else set()
            share[i] = len(sh[i] & others) / len(sh[i])
    return share


def flag_recurring(df: pd.DataFrame) -> pd.Series:
    return recurrence_share(df) >= RECUR_SHARE


ROLES = [("human_ref", 0.60), ("ai_source", 0.20), ("validation", 0.20)]


def usable(line: str) -> bool:
    words = line.split()
    if len(words) < LINE_MIN_WORDS:
        return False
    chars = re.sub(r"\s", "", line)
    return sum(c.isdigit() for c in chars) / max(len(chars), 1) <= MAX_DIGIT_SHARE


def trim(text: str, max_words: int = MAX_WORDS) -> str:
    """Cut to at most max_words, ending at a sentence boundary when possible."""
    words = text.split()
    if len(words) <= max_words:
        return text
    cut = " ".join(words[:max_words])
    end = max(cut.rfind(". "), cut.rfind(".\""), cut.rfind(".”"))
    return cut[: end + 1] if end > len(cut) // 2 else cut


def clean_start(text: str) -> str:
    """Drop a leading sentence fragment (a paragraph split by a page break)."""
    if text and text[0].islower():
        m = re.search(r"[.!?][\"”’)]?\s+(?=[A-Z])", text)
        return text[m.end():] if m else ""
    return text


def passages(text: str) -> list[str]:
    """Group consecutive usable lines into passages of MIN_WORDS-MAX_WORDS."""
    out, buf = [], []

    def flush():
        p = trim(clean_start(" ".join(buf)))
        if len(p.split()) >= MIN_WORDS:
            out.append(p)

    for line in (text or "").split("\n"):
        line = re.sub(r"\s+", " ", line).strip()
        if not usable(line):
            if buf:
                flush()
            buf = []
            continue
        buf.append(line)
        if len(" ".join(buf).split()) >= MIN_WORDS + 30:
            flush()
            buf = []
    if buf:
        flush()
    return out


def role_for(accession: str, seed: int = SEED) -> str:
    """Stable pseudo-random role per document (same result on every computer)."""
    u = int(hashlib.sha256(f"{seed}:{accession}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    cum = 0.0
    for role, share in ROLES:
        cum += share
        if u < cum:
            return role
    return ROLES[-1][0]


def build(docs: pd.DataFrame) -> pd.DataFrame:
    pre = docs[(docs.status == "ok") & (docs.filing_date < CHATGPT_RELEASE)]
    rows = []
    for d in pre.itertuples():
        role = role_for(d.accession)
        for i, p in enumerate(q for q in passages(d.text) if not is_boilerplate(q)):
            rows.append({"passage_id": f"{d.accession}_{d.doc_type}_{i:03d}", "cik": d.cik,
                         "ticker": d.ticker, "doc_type": d.doc_type, "period_end": d.period_end,
                         "filing_date": d.filing_date, "accession": d.accession, "role": role,
                         "n_words": len(p.split()), "text": p})
    out = pd.DataFrame(rows)
    if len(out):
        out["recur_share"] = recurrence_share(out).round(3)
        out["recurring"] = out.recur_share >= RECUR_SHARE
    return out


def main():
    docs = pd.read_parquet(PROCESSED / "text_docs.parquet")
    out = build(docs)
    out.to_parquet(PROCESSED / "passages.parquet", index=False)
    print(f"Pre-ChatGPT documents used: {out.accession.nunique():,} "
          f"(filed before {CHATGPT_RELEASE}); passages: {len(out):,}")
    print(out.pivot_table(index="doc_type", columns="role", values="passage_id",
                          aggfunc="count", fill_value=0).to_string())
    q = out.groupby("doc_type").recur_share.quantile([.25, .5, .75, .9]).unstack().round(2)
    print("\nShare of each passage's 8-word sequences found in another filing of the same firm:")
    print(q.to_string())
    rec = out.groupby("doc_type").recurring.mean().round(3).to_dict()
    print(f"Recurring template passages (>= {RECUR_SHARE:.0%}; kept as human text, not rewritten): {rec}")
    print(f"Median passage length: {out.n_words.median():.0f} words")
    print(f"Saved to {PROCESSED / 'passages.parquet'}")


if __name__ == "__main__":
    main()
