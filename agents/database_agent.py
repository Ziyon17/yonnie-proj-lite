"""
Database Agent
--------------
Writes scraped job links to your Notion database.
No summarization — stores title, company, and link directly.

Notion DB columns expected:
  Title         — text  (job title @ company)
  Agent Name    — text  (which agent/source collected this)
  Function Tag  — select (job function category)
  Details       — text  (job URL)
"""

import logging

import requests

import config
from agents.scraper_agent import RawJobData

logger = logging.getLogger(__name__)

NOTION_API_BASE = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"

HEADERS = {
    "Authorization": f"Bearer {config.NOTION_TOKEN}",
    "Content-Type": "application/json",
    "Notion-Version": NOTION_VERSION,
}


def _page_exists(url: str) -> bool:
    """Check if a job with this URL already exists in the database."""
    payload = {
        "filter": {
            "property": "Details",
            "rich_text": {"contains": url},
        }
    }
    resp = requests.post(
        f"{NOTION_API_BASE}/databases/{config.NOTION_DATABASE_ID}/query",
        headers=HEADERS,
        json=payload,
    )
    if resp.status_code == 200:
        return len(resp.json().get("results", [])) > 0
    return False


def write_job(raw: RawJobData, agent_name: str = "LinkedIn Email Agent") -> bool:
    """
    Write a single scraped job to Notion (title, company, link only).
    Returns True if written successfully, False otherwise.
    """
    if raw.error:
        logger.warning(f"Skipping job with scrape error: {raw.url} — {raw.error}")
        return False

    if _page_exists(raw.url):
        logger.info(f"Already in Notion, skipping: {raw.url}")
        return False

    title = f"{raw.title} @ {raw.company}" if raw.title or raw.company else raw.url

    payload = {
        "parent": {"database_id": config.NOTION_DATABASE_ID},
        "properties": {
            "Title": {
                "title": [{"text": {"content": title}}]
            },
            "Agent Name": {
                "rich_text": [{"text": {"content": agent_name}}]
            },
            "Function Tag": {
                "multi_select": [{"name": "Job Hunt"}]
            },
            "Details": {
                "rich_text": [{"text": {"content": raw.url}}]
            },
        },
    }

    resp = requests.post(
        f"{NOTION_API_BASE}/pages",
        headers=HEADERS,
        json=payload,
    )

    if resp.status_code == 200:
        logger.info(f"Written to Notion: {title}")
        return True
    else:
        logger.error(f"Notion write failed ({resp.status_code}): {resp.text}")
        return False


def write_jobs(raw_jobs: list[RawJobData], agent_name: str = "LinkedIn Email Agent") -> int:
    """Write all scraped jobs. Returns count of successfully written jobs."""
    written = 0
    for raw in raw_jobs:
        if write_job(raw, agent_name):
            written += 1
    logger.info(f"Wrote {written}/{len(raw_jobs)} jobs to Notion")
    return written
