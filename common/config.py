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

# Study design
SAMPLE_START_FY = 2019
SAMPLE_END_FY = 2025
CHATGPT_RELEASE = "2022-11-30"
SEED = 20261201

for p in (RAW, INTERIM, PROCESSED):
    p.mkdir(parents=True, exist_ok=True)
