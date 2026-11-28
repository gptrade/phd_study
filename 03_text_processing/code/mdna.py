"""Extract the MD&A section (Item 7) from an EDGAR 10-K full submission file.

Pipeline:  submission .txt -> main 10-K document -> plain text -> Item 7 text.

Every filing gets a status instead of being dropped silently:
  ok            MD&A found and long enough
  by_reference  MD&A incorporated by reference (usually into Exhibit 13)
  too_short     a section was found but is under MIN_WORDS
  no_item7      no Item 7 heading found
  no_10k_doc    the submission has no 10-K document
"""
import re

from bs4 import BeautifulSoup

MIN_WORDS = 500
NUMERIC_TABLE_SHARE = 0.15  # drop tables where >15% of characters are digits

_DOC = re.compile(r"<DOCUMENT>(.*?)</DOCUMENT>", re.S | re.I)
_TYPE = re.compile(r"<TYPE>\s*([^\s<]+)", re.I)
_TEXT = re.compile(r"<TEXT>(.*?)</TEXT>", re.S | re.I)

_SEP = r"[\s\.\:\-–—]*"
_START = re.compile(r"item" + _SEP + r"7" + _SEP + r"(?!a)management['’`s]*\s+discussion", re.I)
_END = re.compile(
    r"item" + _SEP + r"7" + _SEP + r"a" + _SEP + r"quantitative"
    r"|item" + _SEP + r"8" + _SEP + r"(?:consolidated\s+)?financial\s+statements",
    re.I,
)


def main_document(submission: str) -> str | None:
    """Return the body of the first document whose TYPE is 10-K / 10-K405 / 10-KT."""
    for doc in _DOC.findall(submission):
        t = _TYPE.search(doc)
        if t and t.group(1).upper() in {"10-K", "10-K405", "10-KT"}:
            body = _TEXT.search(doc)
            return body.group(1) if body else doc
    return None


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "ix:header"]):
        tag.decompose()
    for table in soup.find_all("table"):
        s = re.sub(r"\s", "", table.get_text())
        if s and sum(c.isdigit() for c in s) / len(s) > NUMERIC_TABLE_SHARE:
            table.decompose()
    text = soup.get_text("\n")
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def extract_mdna(text: str) -> tuple[str, str]:
    """Return (mdna_text, status). Picks the longest Item 7 -> Item 7A/8 span,
    which skips the table of contents."""
    starts = [m.start() for m in _START.finditer(text)]
    if not starts:
        return "", "no_item7"
    ends = [m.start() for m in _END.finditer(text)]
    best = ""
    for s in starts:
        e = next((e for e in ends if e > s + 200), None)
        span = text[s:e] if e else text[s:s + 400_000]
        if len(span) > len(best):
            best = span
    n = len(best.split())
    if n < MIN_WORDS:
        if re.search(r"incorporated\s+(herein\s+)?by\s+reference", best, re.I):
            return best, "by_reference"
        return best, "too_short"
    return best, "ok"


def process_submission(submission: str) -> dict:
    doc = main_document(submission)
    if doc is None:
        return {"status": "no_10k_doc", "n_words_doc": 0, "n_words_mdna": 0, "mdna_text": ""}
    text = html_to_text(doc) if re.search(r"<html|<div|<p[ >]", doc[:5000], re.I) else doc
    mdna, status = extract_mdna(text)
    return {"status": status, "n_words_doc": len(text.split()),
            "n_words_mdna": len(mdna.split()), "mdna_text": mdna}
