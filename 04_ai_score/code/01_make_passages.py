"""Step 1 of the AI score: cut pre-ChatGPT text into passages and split them.

    python 04_ai_score/code/01_make_passages.py

Only documents FILED BEFORE ChatGPT's release (CHATGPT_RELEASE) are used, so
every passage is human-written. Each passage is one or more consecutive
paragraphs, 120-350 words, from an MD&A (10-K, 10-Q) or an earnings release.
Lines that are mostly numbers or short headings are skipped.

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
        for i, p in enumerate(passages(d.text)):
            rows.append({"passage_id": f"{d.accession}_{d.doc_type}_{i:03d}", "cik": d.cik,
                         "ticker": d.ticker, "doc_type": d.doc_type, "period_end": d.period_end,
                         "filing_date": d.filing_date, "accession": d.accession, "role": role,
                         "n_words": len(p.split()), "text": p})
    return pd.DataFrame(rows)


def main():
    docs = pd.read_parquet(PROCESSED / "text_docs.parquet")
    out = build(docs)
    out.to_parquet(PROCESSED / "passages.parquet", index=False)
    print(f"Pre-ChatGPT documents used: {out.accession.nunique():,} "
          f"(filed before {CHATGPT_RELEASE}); passages: {len(out):,}")
    print(out.pivot_table(index="doc_type", columns="role", values="passage_id",
                          aggfunc="count", fill_value=0).to_string())
    print(f"\nMedian passage length: {out.n_words.median():.0f} words")
    print(f"Saved to {PROCESSED / 'passages.parquet'}")


if __name__ == "__main__":
    main()
