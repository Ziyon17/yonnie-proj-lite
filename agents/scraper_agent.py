"""
Scraper Agent
-------------
Takes a list of LinkedIn job URLs and uses Playwright to visit each one,
extracting the raw job title, company name, and job description text.
"""

import asyncio
import logging
from dataclasses import dataclass

from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

logger = logging.getLogger(__name__)

# How long to wait for a page to load (ms)
PAGE_TIMEOUT = 15_000
# Delay between requests to be polite
REQUEST_DELAY_SEC = 2.0


@dataclass
class RawJobData:
    url: str
    title: str
    company: str
    description: str
    error: str | None = None


async def _scrape_one(page, url: str) -> RawJobData:
    try:
        await page.goto(url, timeout=PAGE_TIMEOUT, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)  # let JS render

        # LinkedIn job page selectors (as of 2024-2026)
        title = await page.evaluate("""
            () => {
                const el = document.querySelector(
                    'h1.top-card-layout__title, h1.t-24, h1[class*="top-card"]'
                );
                return el ? el.innerText.trim() : '';
            }
        """)

        company = await page.evaluate("""
            () => {
                const el = document.querySelector(
                    'a.topcard__org-name-link, span.topcard__flavor, '
                    + '.job-details-jobs-unified-top-card__company-name a, '
                    + '.job-details-jobs-unified-top-card__company-name'
                );
                return el ? el.innerText.trim() : '';
            }
        """)

        description = await page.evaluate("""
            () => {
                const el = document.querySelector(
                    '.description__text, '
                    + '.jobs-description__content, '
                    + '.job-details-jobs-unified-top-card__job-insight, '
                    + 'div[class*="description"]'
                );
                return el ? el.innerText.trim() : '';
            }
        """)

        if not description:
            # Fallback: grab the main content area text
            description = await page.evaluate("""
                () => {
                    const el = document.querySelector('main');
                    return el ? el.innerText.trim().slice(0, 5000) : '';
                }
            """)

        if not title and not description:
            return RawJobData(
                url=url, title="", company="", description="",
                error="Could not extract content — LinkedIn may require login"
            )

        return RawJobData(url=url, title=title, company=company, description=description)

    except PlaywrightTimeout:
        return RawJobData(url=url, title="", company="", description="",
                          error="Page load timeout")
    except Exception as e:
        return RawJobData(url=url, title="", company="", description="",
                          error=str(e))


async def scrape_jobs_async(urls: list[str]) -> list[RawJobData]:
    results = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        )
        page = await context.new_page()

        for i, url in enumerate(urls):
            logger.info(f"Scraping [{i+1}/{len(urls)}]: {url}")
            result = await _scrape_one(page, url)

            if result.error:
                logger.warning(f"  Error: {result.error}")
            else:
                logger.info(f"  OK: {result.title} @ {result.company}")

            results.append(result)

            if i < len(urls) - 1:
                await asyncio.sleep(REQUEST_DELAY_SEC)

        await browser.close()

    return results


def scrape_jobs(urls: list[str]) -> list[RawJobData]:
    """Synchronous wrapper for use outside async context."""
    return asyncio.run(scrape_jobs_async(urls))
