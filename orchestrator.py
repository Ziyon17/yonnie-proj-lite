"""
Orchestrator
------------
Coordinates agents in sequence:
  Gmail -> URLs -> Playwright scrape -> Notion write -> WhatsApp notify

No LLM summarization. Jobs are stored as title + company + link.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime

from agents.email_agent import fetch_job_urls
from agents.scraper_agent import scrape_jobs
from agents.database_agent import write_jobs
from agents.notifier_agent import send_run_summary, send_message

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    source: str
    started_at: datetime
    finished_at: datetime | None = None
    urls_found: int = 0
    scraped: int = 0
    written: int = 0
    errors: list[str] = field(default_factory=list)
    success: bool = False


def run_linkedin_pipeline(trigger: str = "whatsapp") -> PipelineResult:
    """
    LinkedIn job pipeline:
      Gmail -> URLs -> Playwright scrape -> Notion write -> WhatsApp notify
    """
    result = PipelineResult(source="LinkedIn", started_at=datetime.now())
    logger.info(f"=== LinkedIn Pipeline START (trigger={trigger}) ===")

    # Step 1: Email Agent — get job URLs
    try:
        urls = fetch_job_urls(hours_back=72)
        result.urls_found = len(urls)
        logger.info(f"Step 1 complete: {len(urls)} URLs found")
    except Exception as e:
        msg = f"Email agent failed: {e}"
        logger.error(msg)
        result.errors.append(msg)
        send_message(f"[Job Agent ERROR] {msg}")
        result.finished_at = datetime.now()
        return result

    if not urls:
        logger.info("No new job URLs found. Pipeline done.")
        result.finished_at = datetime.now()
        result.success = True
        send_run_summary(0, 0, 0, trigger)
        return result

    # Step 2: Scraper Agent — get title + company for each URL
    try:
        raw_jobs = scrape_jobs(urls)
        result.scraped = sum(1 for j in raw_jobs if not j.error)
        result.errors.extend(j.error for j in raw_jobs if j.error)
        logger.info(f"Step 2 complete: {result.scraped}/{len(urls)} scraped successfully")
    except Exception as e:
        msg = f"Scraper agent failed: {e}"
        logger.error(msg)
        result.errors.append(msg)
        send_message(f"[Job Agent ERROR] {msg}")
        result.finished_at = datetime.now()
        return result

    # Step 3: Database Agent — write to Notion
    try:
        result.written = write_jobs(raw_jobs, agent_name="LinkedIn Email Agent")
        logger.info(f"Step 3 complete: {result.written} jobs written to Notion")
    except Exception as e:
        msg = f"Database agent failed: {e}"
        logger.error(msg)
        result.errors.append(msg)

    # Step 4: Notifier Agent — WhatsApp summary
    result.finished_at = datetime.now()
    result.success = True
    send_run_summary(
        jobs_found=result.urls_found,
        jobs_written=result.written,
        errors=len(result.errors),
        trigger=trigger,
    )

    logger.info(
        f"=== LinkedIn Pipeline DONE: "
        f"{result.urls_found} found, {result.written} written, "
        f"{len(result.errors)} errors ==="
    )
    return result


def run_all_pipelines(trigger: str = "whatsapp") -> list[PipelineResult]:
    results = []
    results.append(run_linkedin_pipeline(trigger=trigger))
    return results


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    run_all_pipelines(trigger="manual")
