"""Offline tests for the passage sampler and the AI-text generator (no model needed).

    python -m pytest 04_ai_score/code
"""
import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace(".py", ""), HERE / name)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mp = load("01_make_passages.py")
gen = load("02_generate_ai_text.py")
import llm_backends  # noqa: E402

SENT = "Revenue increased because demand for cloud services grew across all regions this year."


def test_passages_lengths_and_filters():
    text = "\n".join(["Results of Operations",                     # heading: skipped
                      " ".join([SENT] * 10),                       # 130 words
                      "Revenue 1,234 2,345 3,456 4,567 5,678 6,789 7,890 8,901 9,012 1,111 2,222 3,333 4,444 5,555 6,666",
                      " ".join([SENT] * 40)])                      # 520 words: trimmed
    ps = mp.passages(text)
    assert len(ps) == 2
    assert all(mp.MIN_WORDS <= len(p.split()) <= mp.MAX_WORDS for p in ps)
    assert all("1,234" not in p for p in ps)
    assert ps[1].endswith(".")                                     # trimmed at a sentence end


def test_passage_never_starts_mid_sentence():
    text = "inventory provisions, warranty costs, or product delays. " + " ".join([SENT] * 12)
    p = mp.passages(text)[0]
    assert p.startswith("Revenue increased")


def test_roles_stable_and_roughly_60_20_20():
    accs = [f"0000000000-21-{i:06d}" for i in range(3000)]
    roles = pd.Series([mp.role_for(a) for a in accs]).value_counts(normalize=True)
    assert abs(roles["human_ref"] - 0.6) < 0.04 and abs(roles["ai_source"] - 0.2) < 0.04
    assert mp.role_for(accs[0]) == mp.role_for(accs[0])


def test_only_documents_filed_before_chatgpt():
    docs = pd.DataFrame([
        {"cik": 1, "ticker": "A", "doc_type": "10-K", "period_end": "2021-12-31", "filing_date": "2022-02-01",
         "accession": "a1", "status": "ok", "text": " ".join([SENT] * 12)},
        {"cik": 1, "ticker": "A", "doc_type": "10-Q", "period_end": "2022-09-30", "filing_date": "2022-11-30",
         "accession": "a2", "status": "ok", "text": " ".join([SENT] * 12)},   # filed on release day: excluded
    ])
    out = mp.build(docs)
    assert set(out.accession) == {"a1"}


def _passages(n_per_firm=10):
    rows = []
    for t in ["AAPL", "MSFT", "NVDA"]:
        for dt in ["10-K", "ER"]:
            for i in range(n_per_firm):
                rows.append({"passage_id": f"{t}_{dt}_{i}", "ticker": t, "doc_type": dt,
                             "role": "ai_source" if i % 2 else "human_ref", "n_words": 150,
                             "text": f"{t} passage {i}. " + SENT * 5})
    return pd.DataFrame(rows)


def test_sample_balanced_across_firms():
    s = gen.sample(_passages(), per_type=6)
    assert (s.role == "ai_source").all()
    assert s.groupby("doc_type").size().tolist() == [6, 6]
    assert s[s.doc_type == "10-K"].ticker.value_counts().tolist() == [2, 2, 2]


class FakeBackend:
    name = "fake:test-model"

    def __init__(self, fail_after=None):
        self.calls, self.fail_after = 0, fail_after

    def complete(self, prompt):
        self.calls += 1
        if self.fail_after is not None and self.calls > self.fail_after:
            raise llm_backends.QuotaExhausted("daily limit")
        if prompt.startswith("Read the paragraph below"):
            return "- revenue grew\n- cloud demand"
        return "Here is the paragraph:\n**" + " ".join(["Revenue grew on strong cloud demand."] * 25) + "**"


def test_run_two_stage_resumable_and_stops_on_quota(tmp_path):
    todo = gen.sample(_passages(), per_type=6)
    path = tmp_path / "fake_draft.jsonl"
    n1 = gen.run(FakeBackend(fail_after=4), todo, path, "draft")      # 2 calls per passage
    assert n1 == 2
    n2 = gen.run(FakeBackend(), todo, path, "draft")                   # resumes, no duplicates
    recs = [json.loads(line) for line in path.read_text().splitlines()]
    assert n2 == 10 and len(recs) == 12 and len({r["passage_id"] for r in recs}) == 12
    r = recs[0]
    assert r["model"] == "fake:test-model" and r["prompt_version"] == gen.PROMPT_VERSION
    assert not r["ai_text"].startswith("Here is") and "*" not in r["ai_text"]
    assert r["outline"].startswith("- revenue")


def test_polish_mode_single_call(tmp_path):
    todo = gen.sample(_passages(), per_type=2)
    fb = FakeBackend()
    gen.run(fb, todo, tmp_path / "p.jsonl", "polish")
    assert fb.calls == len(todo)


class _Resp:
    def __init__(self, code, payload=None, text=""):
        self.status_code, self._p, self.text = code, payload, text

    def json(self):
        return self._p


def test_gemini_parses_answer_and_detects_daily_quota(monkeypatch):
    b = llm_backends.GeminiBackend("gemini-test", "KEY", min_interval=0)
    ok = _Resp(200, {"candidates": [{"content": {"parts": [{"text": "A paragraph."}]}}]})
    monkeypatch.setattr(llm_backends.requests, "post", lambda *a, **k: ok)
    assert b.complete("x") == "A paragraph."
    quota = _Resp(429, text='{"error": {"message": "Quota exceeded for GenerateRequestsPerDayPerProjectPerModel"}}')
    monkeypatch.setattr(llm_backends.requests, "post", lambda *a, **k: quota)
    try:
        b.complete("x")
        raise AssertionError("expected QuotaExhausted")
    except llm_backends.QuotaExhausted:
        pass


def test_output_file_name_from_model():
    assert gen.output_path("mlx:mlx-community/Qwen2.5-7B-Instruct-4bit", "draft").name == \
        "mlx_mlx-community_Qwen2.5-7B-Instruct-4bit_draft_v4.jsonl"


def test_boilerplate_dropped_but_ordinary_mdna_kept():
    safe_harbor = ("This document contains forward-looking statements concerning AMD, made pursuant to the "
                   "Safe Harbor provisions of the Private Securities Litigation Reform Act of 1995. ") * 3
    one_mention = "Our outlook reflects strong demand. These forward-looking statements reflect current expectations. " + SENT * 8
    assert mp.is_boilerplate(safe_harbor)
    assert not mp.is_boilerplate(one_mention)
    assert not mp.is_boilerplate(" ".join([SENT] * 12))


def test_draft_prompt_asks_for_original_length():
    fb = FakeBackend()
    seen = []
    fb.complete = lambda prompt: (seen.append(prompt), "- note")[1] if prompt.startswith("Read") else \
        (seen.append(prompt), " ".join(["Revenue grew on strong cloud demand."] * 10))[1]
    row = _passages().iloc[0]
    gen.generate_one(fb, row.to_frame().T.itertuples().__next__(), "draft")
    assert "127 to 172 words" in seen[1]          # 150 words +/- 15%


def test_recurring_template_text_flagged_per_firm():
    nongaap = ("The Company presents Adjusted EBITDA as a supplemental measure of its performance because "
               "management believes it assists investors in comparing performance across reporting periods. ") * 4
    df = pd.DataFrame([
        {"cik": 1, "doc_type": "ER", "accession": "q1", "text": nongaap},
        {"cik": 1, "doc_type": "ER", "accession": "q2", "text": nongaap.replace("Company", "company")},
        {"cik": 1, "doc_type": "ER", "accession": "q2", "text": " ".join([SENT] * 12)},
        {"cik": 2, "doc_type": "ER", "accession": "z1", "text": nongaap},   # other firm, single filing
    ])
    assert mp.flag_recurring(df).tolist() == [True, True, False, False]


def test_sample_skips_recurring():
    p = _passages().assign(recurring=lambda d: d.passage_id.str.endswith("_1"))
    s = gen.sample(p, per_type=50)
    assert not s.recurring.any()


def test_short_draft_is_expanded_once():
    calls = []

    class Short:
        name = "fake:short"

        def complete(self, prompt):
            calls.append(prompt[:20])
            if prompt.startswith("Read"):
                return "- note"
            if prompt.startswith("The paragraph below is too short"):
                return " ".join(["Revenue grew strongly on cloud demand."] * 22)
            return "Revenue grew."
    row = next(_passages().head(1).itertuples())
    rec = gen.generate_one(Short(), row, "draft")
    assert rec["expanded"] is True and rec["ai_words"] >= 120 and len(calls) == 3


def test_comparative_period_carryover_is_not_template():
    """Next year's 10-Q repeats this year's figures; that alone must not flag the passage."""
    y1 = ("Net revenue for the three months ended June 29, 2019 was $1.53 billion, a 13% decrease compared to "
          "the prior year period, primarily due to lower graphics channel sales and lower semi-custom revenue. ")
    y2 = ("Net revenue for the three months ended June 27, 2020 was $1.93 billion, a 26% increase compared to "
          "net revenue of $1.53 billion for the prior year period, primarily due to higher Ryzen processor sales. ")
    df = pd.DataFrame([{"cik": 1, "doc_type": "10-Q", "accession": "a", "text": y1 * 3},
                       {"cik": 1, "doc_type": "10-Q", "accession": "b", "text": y2 * 3}])
    assert not mp.flag_recurring(df).any()
