"""Step 2 of the AI score: build the AI reference corpus from human passages.

    python 04_ai_score/code/02_generate_ai_text.py --model mlx:mlx-community/Qwen2.5-7B-Instruct-4bit
    python 04_ai_score/code/02_generate_ai_text.py --model gemini:gemini-2.5-flash

Method (as in Liang et al. 2024): for each "ai_source" passage the model
  1. writes a short list of the passage's key points (facts and figures), then
  2. drafts a new paragraph from those points alone.
Because step 2 never sees the original wording, the result carries the
model's own word choices, which is what the word-frequency estimator needs.
`--mode polish` instead asks the model to edit the original paragraph
(firms may use AI to polish rather than draft); used as a robustness check.

Sample: up to --per-type passages per document type (10-K, 10-Q, ER), spread
evenly across firms. Results are appended to
data/interim/ai_corpus/<model>_<mode>.jsonl, one line per passage, with the
model name, prompt version and time. Re-running skips passages already done,
so the script can be stopped (Ctrl+C) and restarted at any time.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from common.config import GEMINI_API_KEY, INTERIM, PROCESSED, SEED  # noqa: E402
from llm_backends import QuotaExhausted, make_backend  # noqa: E402

PROMPT_VERSION = "v4-2026-12-01"
OUT_DIR = INTERIM / "ai_corpus"
DOC_LABEL = {
    "10-K": "the Management's Discussion and Analysis section of an annual report (Form 10-K)",
    "10-Q": "the Management's Discussion and Analysis section of a quarterly report (Form 10-Q)",
    "ER": "a quarterly earnings press release",
}

OUTLINE = """Read the paragraph below from {label} of a large U.S. public company.
Write 3 to 6 brief notes on what it says, as a reporter would jot them down.
Use your own short phrases of at most 12 words each; do not copy sentences or phrases from the paragraph.
Keep every number, percentage, product and company name exactly. Do not add anything.

Paragraph:
{text}"""

DRAFT = """You are an experienced writer preparing {label} for a large U.S. public company.
Using only the notes below, write one polished, fluent paragraph of {lo} to {hi} words.
Write natural, well-connected prose in your own style: explain how the points relate, as a finished disclosure would.
Keep every number, percentage and name exactly as given, and add no facts that are not in the notes.
Return only the paragraph, without a title, bullet points or comments.

Notes:
{outline}"""

EXPAND = """The paragraph below is too short. Rewrite it as one fluent paragraph of {lo} to {hi} words.
Use only the information it already contains: you may rephrase, restate points more fully and add
connecting sentences, but do not add any new reasons, causes, facts, numbers or names.
Return only the paragraph.

Paragraph:
{text}"""

POLISH = """Below is a paragraph from {label} of a large U.S. public company.
Revise it to improve clarity, flow and readability, as a professional editor would.
Keep every fact, number and name. Return only the revised paragraph.

Paragraph:
{text}"""


def sample(passages: pd.DataFrame, per_type: int, seed: int = SEED) -> pd.DataFrame:
    """Up to per_type ai_source passages per document type, balanced across firms."""
    src = passages[passages.role == "ai_source"]
    if "recurring" in src:                   # template text is not something a writer would draft
        src = src[~src.recurring]
    parts = []
    for _, g in src.groupby("doc_type"):
        g = g.sample(frac=1, random_state=seed)               # shuffle
        g = g.assign(_k=g.groupby("ticker").cumcount())       # round-robin over firms
        parts.append(g.sort_values(["_k", "ticker"]).head(per_type).drop(columns="_k"))
    return pd.concat(parts).sort_values("passage_id") if parts else src.iloc[0:0]


def clean(text: str) -> str:
    """Strip markdown and labels some models add around the paragraph."""
    text = re.sub(r"^\s*(here is|here's)[^\n]*:\s*\n", "", text, flags=re.I)
    text = re.sub(r"[*_#`]+", "", text)
    return re.sub(r"\s+", " ", text).strip()


def generate_one(backend, row, mode: str) -> dict:
    label = DOC_LABEL[row.doc_type]
    expanded = False
    if mode == "draft":
        outline = backend.complete(OUTLINE.format(label=label, text=row.text))
        lo, hi = int(row.n_words * 0.85), int(row.n_words * 1.15)
        ai = backend.complete(DRAFT.format(label=label, lo=lo, hi=hi, outline=outline))
        if len(clean(ai).split()) < 0.75 * row.n_words:          # small models write short: one expansion
            ai = backend.complete(EXPAND.format(lo=lo, hi=hi, text=clean(ai)))
            expanded = True
    else:
        outline = ""
        ai = backend.complete(POLISH.format(label=label, text=row.text))
    return {"passage_id": row.passage_id, "ticker": row.ticker, "doc_type": row.doc_type,
            "mode": mode, "model": backend.name, "prompt_version": PROMPT_VERSION,
            "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "human_words": row.n_words, "ai_words": len(clean(ai).split()), "expanded": expanded,
            "outline": outline, "ai_text": clean(ai)}


def output_path(model: str, mode: str) -> Path:
    slug = re.sub(r"[^A-Za-z0-9.-]+", "_", model).strip("_")
    return OUT_DIR / f"{slug}_{mode}_{PROMPT_VERSION.split('-')[0]}.jsonl"   # new prompts -> new file


def done_ids(path: Path) -> set:
    if not path.exists():
        return set()
    return {json.loads(line)["passage_id"] for line in path.read_text().splitlines() if line.strip()}


def run(backend, todo: pd.DataFrame, path: Path, mode: str) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    done = done_ids(path)
    todo = todo[~todo.passage_id.isin(done)]
    print(f"{len(done)} already done, {len(todo)} to go -> {path}")
    n = 0
    with path.open("a", encoding="utf-8") as f:
        for row in todo.itertuples():
            try:
                rec = generate_one(backend, row, mode)
            except QuotaExhausted as e:
                print(f"\n{e}. Stopped after {n} new passages; run the same command again later to continue.")
                break
            if rec["ai_words"] < 40:            # empty or refused answer: skip, retry next run
                continue
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            n += 1
            if n % 25 == 0:
                print(f"  {len(done) + n} done")
    return n


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True, help="mlx:<huggingface repo> or gemini:<model>")
    p.add_argument("--mode", choices=["draft", "polish"], default="draft")
    p.add_argument("--per-type", type=int, default=600, help="passages per document type")
    p.add_argument("--limit", type=int, default=0, help="stop after this many (0 = all); for a test run")
    a = p.parse_args()

    todo = sample(pd.read_parquet(PROCESSED / "passages.parquet"), a.per_type)
    if a.limit:                       # test run: spread over firms and document types
        todo = todo.sample(frac=1, random_state=SEED).head(a.limit)
    backend = make_backend(a.model, GEMINI_API_KEY)
    n = run(backend, todo, output_path(backend.name, a.mode), a.mode)
    print(f"Done: {n} new AI passages this run.")


if __name__ == "__main__":
    main()
