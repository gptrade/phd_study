"""Offline tests for the homogenization measures (hom.py) on synthetic texts.

Run:  python -m pytest 07_homogenization/code/test_hom.py -q
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hom  # noqa: E402

GENERIC = "We remain focused on executing our strategy and delivering value to shareholders over the long term."
BOILER = "Our results of operations may be affected by changes in economic conditions and other risks."


def test_prose_drops_table_rows_and_headings():
    text = "Revenue 1,234 2,345 3,456 4,567 5,678 6,789\nResults of Operations\n" + GENERIC
    assert hom.prose(text) == [GENERIC]


def meta(rows):
    return pd.DataFrame(rows, columns=["ticker", "doc_type", "quarter", "period_end", "filing_date"])


def test_peer_similarity_higher_for_firms_using_the_same_words():
    texts = [GENERIC * 3, GENERIC * 2 + " Cloud revenue grew strongly in Azure.", GENERIC,
             "Tesla delivered vehicles from Shanghai and Berlin factories during the quarter overall."]
    m = meta([[t, "ER", "2023Q1", "2022-12-31", "2023-01-25"] for t in "ABCD"])
    X = hom.tfidf_vectors(texts, np.ones(4, bool), min_df=1)
    s = hom.peer_similarity(m, X)
    assert s.iloc[0] > s.iloc[3] and s.iloc[2] > s.iloc[3]


def test_own_past_similarity_uses_document_a_year_earlier():
    texts = [GENERIC, "Completely different words about semiconductors wafers lithography yields.", GENERIC]
    m = meta([["A", "10-Q", q, pe, pe] for q, pe in
              [("2022Q1", "2022-03-31"), ("2022Q2", "2022-06-30"), ("2023Q1", "2023-03-31")]])
    X = hom.tfidf_vectors(texts, np.ones(3, bool), min_df=1)
    s = hom.own_past_similarity(m, X)
    assert np.isnan(s.iloc[0]) and np.isnan(s.iloc[1]) and s.iloc[2] > 0.99


def test_boilerplate_counts_sentences_with_phrases_common_across_firms():
    unique = ["Apple sold many iPhones in Greater China this quarter thanks to strong demand.",
              "Microsoft Azure growth accelerated with new artificial intelligence workloads.",
              "Nvidia data center revenue reached a record on Hopper architecture shipments.",
              "Costco opened new warehouses in Japan and Korea during the fiscal period.",
              "Tesla Cybertruck production ramped at the Austin gigafactory this period."]
    sents = pd.Series([[BOILER, u] for u in unique[:3]] + [[u] for u in unique[3:]])
    m = meta([[t, "10-K", "2021Q1", "2020-12-31", "2021-02-01"] for t in "ABCDE"])
    b = hom.boilerplate(m, sents, min_docs=5)
    assert hom.boilerplate(m, sents).isna().all()          # 5 documents < 10: not comparable
    assert (b.iloc[:3] > 0.3).all() and (b.iloc[3:] == 0).all()


def test_specificity_higher_for_entity_rich_text():
    pytest.importorskip("spacy")
    try:
        nlp = hom.load_nlp()
    except OSError:
        pytest.skip("en_core_web_sm not installed")
    vague = ["We continue to see healthy demand across our businesses and remain optimistic about the future."]
    rich = ["Revenue in Germany rose 12% to $4.2 billion in March 2023, led by Siemens and Volkswagen orders."]
    s = hom.specificity(pd.Series([vague, rich]), nlp)
    assert s.iloc[1] > s.iloc[0] + 0.2
