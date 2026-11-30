"""Project-wide paths and settings. Import from any analysis script:

    from common.config import RAW, PROCESSED, SEC_USER_AGENT
"""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

DATA = ROOT / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"
PROCESSED = DATA / "processed"

# SEC asks every client to identify itself: "Name email@example.com"
SEC_USER_AGENT = os.getenv("SEC_USER_AGENT", "")
WRDS_USERNAME = os.getenv("WRDS_USERNAME", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")   # optional, free tier at aistudio.google.com

# Study design (revised 2026-11-28)
# Sample: the N_FIRMS largest Nasdaq-listed US filers by public float on or before SIZE_DATE
N_FIRMS = 20
SIZE_DATE = "2022-11-30"          # pre-treatment size ranking
CHATGPT_RELEASE = "2022-11-30"
# SEC's ticker file shows today's exchange. Firms listed on Nasdaq now but not
# on SIZE_DATE are excluded here (verified from company announcements; replace
# with CRSP exchange codes once WRDS is available).
NOT_NASDAQ_AT_SIZE_DATE = {
    "WMT": "NYSE until 9 Dec 2025 (moved to Nasdaq)",
    "LIN": "NYSE in 2022 (sole NYSE listing from 2 Mar 2023; moved to Nasdaq later)",
}
# Period: fiscal 2019 to the end of Q3 2026
PERIOD_START = "2019-01-01"       # 10-K/10-Q period-end dates from here...
PERIOD_END = "2026-09-30"         # ...to here
ER_FILED_FROM = "2019-04-01"      # earnings releases (8-K Item 2.02) filed in this window
ER_FILED_TO = "2026-11-30"        # cover results for fiscal Q1 2019 to Q3 2026
SEED = 20261201

for p in (RAW, INTERIM, PROCESSED):
    p.mkdir(parents=True, exist_ok=True)
