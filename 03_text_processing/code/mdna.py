"""Extract analysable text from 10-K, 10-Q and earnings-release documents.

  10-K  -> Item 7  (MD&A), ends at Item 7A or Item 8
  10-Q  -> Part I Item 2 (MD&A), ends at Item 3 or Item 4
  ER    -> the whole press release (numeric tables removed)

Every document gets a status instead of being dropped silently:
  ok            text found and long enough
  by_reference  MD&A incorporated by reference (e.g. into Exhibit 13)
  too_short     a section was found but is shorter than the minimum
  too_long      longer than any real MD&A: the end heading was probably missed
  not_found     no MD&A heading found
  no_ex99       an earnings 8-K with no Exhibit 99 (release not attached)
"""
import re
import warnings

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

# Filings since 2019 are inline XBRL: HTML that starts with an XML declaration.
# Parsing them as HTML is correct; the warning only says the header is XML.
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

MIN_WORDS = {"10-K": 500, "10-Q": 300, "ER": 150}
MAX_WORDS = {"10-K": 30_000, "10-Q": 20_000, "ER": 20_000}  # longer = boundary error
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


BLOCK_TAGS = ["p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6",
              "table", "section", "ul", "ol", "pre", "hr", "title"]


def er_document(submission: str) -> str | None:
    """The press release from an 8-K full submission: the document typed
    EX-99.1, else the first EX-99.x. None if the 8-K has no EX-99."""
    docs = []
    for doc in _DOC.findall(submission):
        m = _TYPE.search(doc)
        body = _TEXT.search(doc)
        if m:
            docs.append((m.group(1).upper(), body.group(1) if body else doc))
    for wanted in (lambda t: t in ("EX-99.1", "EX-99.01"), lambda t: t.startswith("EX-99")):
        for typ, body in docs:
            if wanted(typ):
                return body
    return None


def html_to_text(html: str) -> str:
    """Plain text with one line per block (paragraph, div, table row).
    Inline elements (spans, links, inline-XBRL tags) stay on their line, so a
    cross-reference inside a sentence never looks like a heading."""
    if not re.search(r"<html|<div|<p[ >]|<body|<table", html[:20000], re.I):
        return re.sub(r"[ \t]+", " ", html).strip()  # plain-text document
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "ix:header"]):
        tag.decompose()
    for table in soup.find_all("table"):
        s = re.sub(r"\s", "", table.get_text())
        if s and sum(c.isdigit() for c in s) / len(s) > NUMERIC_TABLE_SHARE:
            table.decompose()
    for cell in soup.find_all(["td", "th"]):
        cell.insert_after(" ")
    for tag in soup.find_all(BLOCK_TAGS):
        tag.insert_after("\n")
    text = soup.get_text("").replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n[ \n]*", "\n", text)
    return text.strip()


HEADING_MAX_WORDS = 40  # a heading line is short; a cross-reference sits in a long sentence


def heading_positions(pattern: re.Pattern, text: str) -> list[int]:
    """Matches that begin a line and whose line is short, i.e. real headings
    (or table-of-contents entries), not cross-references inside sentences."""
    out = []
    for m in pattern.finditer(text):
        line_start = text.rfind("\n", 0, m.start()) + 1
        if text[line_start:m.start()].strip(" \t\"“'‘"):
            continue
        line_end = text.find("\n", m.start())
        line = text[m.start(): line_end if line_end != -1 else None]
        if len(line.split()) <= HEADING_MAX_WORDS:
            out.append(m.start())
    return out


# Headings that end the MD&A even when a firm keeps going under the same Item:
# PepsiCo prints its financial statements inside Item 7, Qualcomm its full
# risk factors inside the 10-Q MD&A (2019-2024). Only applied from STOP_AFTER
# words into the section, so tables of contents and early cross-references
# never cut it short.
INNER_STOP = re.compile(
    r"notes\s+to\s+(the\s+)?(condensed\s+)?consolidated(\s+condensed)?\s+financial\s+statements"
    r"|consolidated(\s+condensed)?\s+(statements?\s+of\s+(income|operations|earnings|comprehensive|cash\s+flows|financial\s+position)"
    r"|balance\s+sheets?)\b"
    r"|report\s+of\s+independent\s+registered\s+public\s+accounting\s+firm"
    r"|risk\s+factors\s*(summary)?\s*:?\s*$",
    re.I | re.M)
STOP_AFTER = 1_000  # words

# Firms with a "Form 10-K/10-Q Cross-Reference Index" (Intel, Honeywell) use
# their own chapter titles; "Item 7" only appears in the index at the back.
CROSS_REF_INDEX = re.compile(r"form\s+10-[kq]\s+cross.reference\s+index", re.I)
CHAPTER_START = re.compile(r"management['’`s]*\s+discussion\s+and\s+analysis", re.I)
CHAPTER_END = re.compile(
    r"quantitative\s+and\s+qualitative\s+disclosures|risk\s+factors|financial\s+statements"
    r"|controls\s+and\s+procedures|notes\s+to\s+(the\s+)?consolidated|consolidated\s+statements?\s+of"
    r"|report\s+of\s+independent|form\s+10-[kq]\s+cross.reference", re.I)


def _longest_span(text: str, starts: list[int], ends: list[int]) -> str:
    best = ""
    for s in starts:
        e = next((e for e in ends if e > s), None)
        span = text[s:e] if e else text[s:s + 400_000]
        if len(span) > len(best):
            best = span
    return best


def _cut_inner(section: str) -> str:
    """Cut at the first financial-statement or risk-factor heading that comes
    at least STOP_AFTER words into the section."""
    words_before = 0
    last = 0
    for pos in heading_positions(INNER_STOP, section):
        words_before += len(section[last:pos].split())
        last = pos
        if words_before >= STOP_AFTER:
            return section[:pos]
    return section


def _status(section: str, doc_type: str) -> str:
    n = len(section.split())
    if n < MIN_WORDS[doc_type]:
        if re.search(r"incorporated\s+(herein\s+)?by\s+reference", section, re.I):
            return "by_reference"
        return "too_short"
    if n > MAX_WORDS[doc_type]:
        return "too_long"
    return "ok"


def find_section(text: str, doc_type: str) -> tuple[str, str, str]:
    """Return (section, status, method). method is "item" (Item 7 / Item 2
    headings) or "chapter" (cross-reference-index filers)."""
    start_re, end_re = PATTERNS[doc_type]
    starts = heading_positions(start_re, text)
    section = _cut_inner(_longest_span(text, starts, heading_positions(end_re, text))) if starts else ""
    status = _status(section, doc_type) if starts else "not_found"
    if status in ("too_short", "not_found") and CROSS_REF_INDEX.search(text):
        chapter = _longest_span(text, heading_positions(CHAPTER_START, text),
                                heading_positions(CHAPTER_END, text))
        chapter = _cut_inner(chapter)
        if len(chapter.split()) > len(section.split()):
            return chapter, _status(chapter, doc_type), "chapter"
    return section, status, "item"


def extract_section(text: str, doc_type: str) -> tuple[str, str]:
    section, status, _ = find_section(text, doc_type)
    return section, status


def extract_mdna(text: str) -> tuple[str, str]:
    """Backward-compatible helper for 10-K text."""
    return extract_section(text, "10-K")


def process_document(raw: str, doc_type: str) -> dict:
    if doc_type == "ER" and "<DOCUMENT>" in raw[:5000].upper():
        raw = er_document(raw)
        if raw is None:
            return {"status": "no_ex99", "method": "", "n_words_doc": 0, "n_words_section": 0, "text": ""}
    text = html_to_text(raw)
    if doc_type == "ER":
        section, method = text, "whole"
        status = "ok" if len(text.split()) >= MIN_WORDS["ER"] else "too_short"
    else:
        section, status, method = find_section(text, doc_type)
    return {"status": status, "method": method, "n_words_doc": len(text.split()),
            "n_words_section": len(section.split()), "text": section}
