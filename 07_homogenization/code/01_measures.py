"""Compute homogenization measures for every extracted document (RQ2).

    python 07_homogenization/code/01_measures.py              # all measures (NER takes ~15 min)
    python 07_homogenization/code/01_measures.py --skip-ner   # reuse specificity from the last run (2 min)
    python 07_homogenization/code/01_measures.py --embed      # also embedding similarities (~20 min)

Only narrative sentences are used (table rows and headings dropped; hom.prose).
Measures per document (definitions in hom.py):
  peer_sim       TF-IDF cosine to other firms, same document type and calendar quarter
  own_sim        TF-IDF cosine to the firm's own same-type document a year earlier
  boilerplate    Lang & Stice-Lawrence (2015) share of words in common-phrase sentences
  specificity    Hope, Hu & Lu (2016) share of words in named entities / numbers / dates
  peer_sim_emb, own_sim_emb   the same similarities with sentence embeddings (--embed)
The TF-IDF vocabulary and weights come from all documents.

Writes
  data/processed/homogenization.parquet            one row per document
  07_homogenization/output/homogenization_by_halfyear.csv  means by document type and half-year
  07_homogenization/output/homogenization_by_halfyear.png
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from common.config import CHATGPT_RELEASE, PROCESSED  # noqa: E402
import hom  # noqa: E402

OUT = HERE.parent / "output"
MEASURES = ["peer_sim", "own_sim", "boilerplate", "specificity"]


def embed_vectors(sents: pd.Series):
    """Mean sentence embedding per document (all-MiniLM-L6-v2), L2-normalised, as sparse
    so the similarity functions can be reused."""
    from scipy.sparse import csr_matrix
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    rows = []
    for i, ss in enumerate(sents, 1):
        e = model.encode(ss[:400] or [""], batch_size=64, normalize_embeddings=True).mean(0)
        rows.append(e / (np.linalg.norm(e) or 1))
        if i % 100 == 0:
            print(f"    embedded {i}/{len(sents)}", flush=True)
    return csr_matrix(np.vstack(rows))


def plot(h: pd.DataFrame, path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    labels = {"peer_sim": "Similarity to other firms", "own_sim": "Similarity to own prior year",
              "boilerplate": "Boilerplate share", "specificity": "Specificity share"}
    cols = [c for c in MEASURES if c in h]
    fig, axes = plt.subplots(1, len(cols), figsize=(4 * len(cols), 3.4))
    for ax, c in zip(np.atleast_1d(axes), cols):
        for dt, g in h.groupby("doc_type"):
            ax.plot(g.half, g[c], marker="o", ms=3, label=dt)
        cut = sorted(h.half.unique()).index("2022H2") if "2022H2" in set(h.half) else None
        if cut is not None:
            ax.axvline(cut + 0.4, color="grey", ls="--", lw=1)
        ax.set_title(labels[c], fontsize=10)
        ax.tick_params(axis="x", rotation=90, labelsize=7)
        ax.grid(alpha=0.3)
    np.atleast_1d(axes)[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-ner", action="store_true")
    ap.add_argument("--embed", action="store_true")
    args = ap.parse_args()

    docs = pd.read_parquet(PROCESSED / "text_docs.parquet")
    docs = docs[docs.status == "ok"].reset_index(drop=True)
    docs["filing_date"] = pd.to_datetime(docs.filing_date)
    docs["quarter"] = docs.filing_date.dt.to_period("Q").astype(str)
    docs["post"] = docs.filing_date >= CHATGPT_RELEASE
    print(f"{len(docs):,} documents")

    print("Narrative sentences...")
    sents = docs.text.map(hom.prose)
    docs["n_prose_sent"] = sents.map(len)
    docs["n_prose_words"] = sents.map(lambda ss: sum(len(s.split()) for s in ss))
    joined = sents.map(" ".join).tolist()

    print("TF-IDF similarities...")
    X = hom.tfidf_vectors(joined)
    docs["peer_sim"] = hom.peer_similarity(docs, X)
    docs["own_sim"] = hom.own_past_similarity(docs, X)
    print("Boilerplate...")
    docs["boilerplate"] = hom.boilerplate(docs, sents)
    prev_path = PROCESSED / "homogenization.parquet"
    if not args.skip_ner:
        print("Specificity (named entities; about 15 minutes)...")
        docs["specificity"] = hom.specificity(sents, hom.load_nlp())
    elif prev_path.exists():          # keep specificity from the last full run
        prev = pd.read_parquet(prev_path)
        if "specificity" in prev:
            docs = docs.merge(prev[["accession", "specificity"]], on="accession", how="left")
            print(f"Specificity kept from the previous run ({docs.specificity.notna().sum():,} documents)")
    if args.embed:
        print("Sentence embeddings...")
        E = embed_vectors(sents)
        docs["peer_sim_emb"] = hom.peer_similarity(docs, E)
        docs["own_sim_emb"] = hom.own_past_similarity(docs, E)

    keep = ["accession", "cik", "ticker", "doc_type", "period_end", "filing_date", "quarter", "post",
            "n_prose_sent", "n_prose_words"] + [c for c in MEASURES + ["peer_sim_emb", "own_sim_emb"] if c in docs]
    res = docs[keep]
    res.to_parquet(PROCESSED / "homogenization.parquet", index=False)

    res = res.assign(half=res.filing_date.dt.year.astype(str) + np.where(res.filing_date.dt.month <= 6, "H1", "H2"))
    cols = [c for c in MEASURES if c in res]
    h = res.groupby(["doc_type", "half"])[cols].mean().reset_index()
    OUT.mkdir(exist_ok=True)
    h.round(4).to_csv(OUT / "homogenization_by_halfyear.csv", index=False)
    plot(h, OUT / "homogenization_by_halfyear.png")

    print("\nMeans before and after ChatGPT (filing date 30 Nov 2022):")
    t = res.groupby(["doc_type", "post"])[cols].mean().unstack("post")
    print((t.round(4)).to_string())
    print(f"\nSaved {PROCESSED / 'homogenization.parquet'} and 07_homogenization/output/")
    print("Next: python 07_homogenization/code/02_tests.py")


if __name__ == "__main__":
    main()
