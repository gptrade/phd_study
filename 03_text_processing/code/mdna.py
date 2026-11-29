"""Extract analysable text from 10-K, 10-Q and earnings-release documents.

  10-K  -> Item 7  (MD&A), ends at Item 7A or Item 8
  10-Q  -> Part I Item 2 (MD&A), ends at Item 3 or Item 4
  ER    -> the whole press release (numeric tables removed)

Every document gets a status instead of being dropped silently:
  ok            text found and long enough
  by_reference  MD&A incorporated by reference (e.g. into Exhibit 13)
  too_short     a section was found but is shorter than the minimum
  not_found     no MD&A heading found
"""
import re
import warnings

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

# Filings since 2019 are inline XBRL: HTML that starts with an XML declaration.
# Parsing them as HTML is correct; the warning only says the header is XML.
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

MIN_WORDS = {"10-K": 500, "10-Q": 300, "ER": 150}
NUMERIC_TABLE_SHARE = 0.15  # drop tables where >15% of characters are digits

_SEP = r"[\s\.\:\-–—]*"
_MDNA = r"management['’`s]*\s+discussion"
PATTERNS = {
    "10-K": (re.compile(r"item" + _SEP + r"7" + _SEP + r"(?!a)" + _MDNA, re.I),
             re.compile(r"item" + _SEP + r"7" + _SEP + r"a" + _SEP + r"quantitative"
                        r"|item" + _SEP + r"8" + _SEP + r"(?:consolidated\s+)?financial\s+statements", re.I)),
    "10-Q": (re.compile(r"item" + _SEP + r"2" + _SEP + _MDNA, re.I),
             re.compile(r"item" + _SEP + r"3" + _SEP + r"quantitative"
                        r"|item" + _SEP + r"4" + _SEP + r"controls", re.I)),
}

# Kept for full-submission (.txt) files used in the later scale-up
_DOC = re.compile(r"<DOCUMENT>(.*?)</DOCUMENT>", re.S | re.I)
_TYPE = re.compile(r"<TYPE>\s*([^\s<]+)", re.I)
_TEXT = re.compile(r"<TEXT>(.*?)</TEXT>", re.S | re.I)


def main_document(submission: str, types=("10-K", "10-K405", "10-KT")) -> str | None:
    for doc in _DOC.findall(submission):
        t = _TYPE.search(doc)
        if t and t.group(1).upper() in types:
            body = _TEXT.search(doc)
            return body.group(1) if body else doc
    return None


def html_to_text(html: str) -> str:
    if not re.search(r"<html|<div|<p[ >]|<body|<table", html[:20000], re.I):
        return re.sub(r"[ \t]+", " ", html).strip()  # plain-text document
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "ix:header"]):
        tag.decompose()
    for table in soup.find_all("table"):
        s = re.sub(r"\s", "", table.get_text())
        if s and sum(c.isdigit() for c in s) / len(s) > NUMERIC_TABLE_SHARE:
            table.decompose()
    text = soup.get_text("\n").replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def extract_section(text: str, doc_type: str) -> tuple[str, str]:
    """Longest start->end span, which skips the table of contents."""
    start_re, end_re = PATTERNS[doc_type]
    starts = [m.start() for m in start_re.finditer(text)]
    if not starts:
        return "", "not_found"
    ends = [m.start() for m in end_re.finditer(text)]
    best = ""
    for s in starts:
        e = next((e for e in ends if e > s + 200), None)
        span = text[s:e] if e else text[s:s + 400_000]
        if len(span) > len(best):
            best = span
    if len(best.split()) < MIN_WORDS[doc_type]:
        if re.search(r"incorporated\s+(herein\s+)?by\s+reference", best, re.I):
            return best, "by_reference"
        return best, "too_short"
    return best, "ok"


def extract_mdna(text: str) -> tuple[str, str]:
    """Backward-compatible helper for 10-K text."""
    return extract_section(text, "10-K")


def process_document(raw: str, doc_type: str) -> dict:
    text = html_to_text(raw)
    if doc_type == "ER":
        section = text
        status = "ok" if len(text.split()) >= MIN_WORDS["ER"] else "too_short"
    else:
        section, status = extract_section(text, doc_type)
    return {"status": status, "n_words_doc": len(text.split()),
            "n_words_section": len(section.split()), "text": section}
