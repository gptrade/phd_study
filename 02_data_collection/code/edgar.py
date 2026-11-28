"""Small SEC EDGAR client: polite rate limit, retries, declared User-Agent.

SEC fair-access rules: identify yourself in the User-Agent and stay at or
below 10 requests per second. We use 8 to leave headroom.
"""
import re
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common.config import SEC_USER_AGENT  # noqa: E402

BASE = "https://www.sec.gov/Archives/"
MAX_PER_SECOND = 8

_last_call = 0.0
_session = None


def session() -> requests.Session:
    global _session
    if _session is None:
        if not SEC_USER_AGENT or "@" not in SEC_USER_AGENT:
            sys.exit('Set SEC_USER_AGENT in .env, e.g. SEC_USER_AGENT="Your Name you@ozu.edu.tr"')
        _session = requests.Session()
        _session.headers.update({"User-Agent": SEC_USER_AGENT, "Accept-Encoding": "gzip, deflate"})
    return _session


def get(url: str, retries: int = 5) -> bytes:
    """GET with rate limiting and exponential back-off on 429/5xx."""
    global _last_call
    for attempt in range(retries):
        wait = 1.0 / MAX_PER_SECOND - (time.monotonic() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.monotonic()
        try:
            r = session().get(url, timeout=60)
        except requests.RequestException:
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 200:
            return r.content
        if r.status_code in (403, 429) or r.status_code >= 500:
            time.sleep(2 ** attempt * (5 if r.status_code == 403 else 1))
            continue
        r.raise_for_status()
    raise RuntimeError(f"Failed after {retries} tries: {url}")


# form.idx rows: Form Type, Company Name, CIK, Date Filed, File Name.
# Columns are separated by 2+ spaces; names can contain single spaces.
_ROW = re.compile(r"^(\S+(?: \S+)*?)\s{2,}(.+?)\s{2,}(\d+)\s{2,}(\d{4}-\d{2}-\d{2})\s+(edgar/\S+)\s*$")


def parse_form_index(text: str) -> list[dict]:
    rows = []
    for line in text.splitlines():
        m = _ROW.match(line)
        if m:
            form, company, cik, date, path = m.groups()
            rows.append({"form": form, "company": company.strip(), "cik": int(cik),
                         "date_filed": date, "path": path,
                         "accession": Path(path).stem})
    return rows
