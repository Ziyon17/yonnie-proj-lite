"""
Email Agent
-----------
Connects to Gmail, finds LinkedIn job alert emails received in the last
12 hours, and extracts all job URLs from them.
"""

import base64
import logging
import quopri
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

import config

logger = logging.getLogger(__name__)

# Only read access needed
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

# LinkedIn job URL patterns — covers both standard and comm variants
# e.g. https://www.linkedin.com/jobs/view/1234567
#      https://www.linkedin.com/comm/jobs/view/1234567
JOB_URL_PATTERNS = [
    re.compile(r"https://www\.linkedin\.com/comm/jobs/view/(\d+)"),
    re.compile(r"https://www\.linkedin\.com/jobs/view/(\d+)"),
]

# LinkedIn tracking/redirect URLs that wrap the real job URL
TRACKING_URL_PATTERN = re.compile(
    r"https://(?:www\.)?linkedin\.com/(?:comm/)?jobs/view/(\d+)"
)


def _get_gmail_service():
    creds = None
    token_path = Path(config.GMAIL_TOKEN_FILE)

    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                config.GMAIL_CREDENTIALS_FILE, SCOPES
            )
            creds = flow.run_local_server(port=0)
        token_path.write_text(creds.to_json())

    return build("gmail", "v1", credentials=creds)


def _get_header(headers: list, name: str) -> str:
    for h in headers:
        if h.get("name", "").lower() == name.lower():
            return h.get("value", "")
    return ""


def _decode_content(data: str, transfer_encoding: str) -> str:
    """Decode base64url Gmail body data, then handle Content-Transfer-Encoding."""
    raw_bytes = base64.urlsafe_b64decode(data)
    # Handle quoted-printable (LinkedIn alert emails use this)
    if transfer_encoding.lower() == "quoted-printable":
        raw_bytes = quopri.decodestring(raw_bytes)
    return raw_bytes.decode("utf-8", errors="ignore")


def _decode_part(payload: dict) -> tuple[str, str]:
    """
    Recursively decode email parts.
    Returns (plain_text, html_text) — we want both to maximize URL coverage.
    """
    plain, html = "", ""
    mime_type = payload.get("mimeType", "")
    headers = payload.get("headers", [])
    transfer_encoding = _get_header(headers, "Content-Transfer-Encoding")

    if mime_type == "text/plain":
        data = payload.get("body", {}).get("data", "")
        if data:
            plain = _decode_content(data, transfer_encoding)
    elif mime_type == "text/html":
        data = payload.get("body", {}).get("data", "")
        if data:
            html = _decode_content(data, transfer_encoding)
    elif "parts" in payload:
        for part in payload["parts"]:
            p, h = _decode_part(part)
            plain += p
            html += h

    return plain, html


def _extract_job_ids_from_html(html: str) -> set[str]:
    """Extract LinkedIn job IDs from href attributes in HTML."""
    job_ids = set()
    # Match href="..." or href='...' containing linkedin job URLs
    href_pattern = re.compile(r'href=["\']([^"\']*linkedin[^"\']*)["\']', re.IGNORECASE)
    for href in href_pattern.findall(html):
        for pattern in JOB_URL_PATTERNS:
            m = pattern.search(href)
            if m:
                job_ids.add(m.group(1))
    return job_ids


def _extract_job_ids_from_text(text: str) -> set[str]:
    """Extract LinkedIn job IDs from plain text."""
    job_ids = set()
    for pattern in JOB_URL_PATTERNS:
        for m in pattern.finditer(text):
            job_ids.add(m.group(1))
    return job_ids


def fetch_job_urls(hours_back: int = 13) -> list[str]:
    """
    Fetch all LinkedIn job URLs from job alert emails received within
    the last `hours_back` hours.

    Returns a deduplicated list of LinkedIn job URLs.
    """
    service = _get_gmail_service()

    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours_back)
    # Gmail date filter is day-level; we filter precisely by timestamp below
    date_str = cutoff.strftime("%Y/%m/%d")
    query = f"from:{config.LINKEDIN_EMAIL_SENDER} after:{date_str}"

    logger.info(f"Searching Gmail with query: {query}")
    result = service.users().messages().list(userId="me", q=query).execute()
    messages = result.get("messages", [])
    logger.info(f"Found {len(messages)} candidate emails")

    all_urls: set[str] = set()

    for msg_ref in messages:
        msg = service.users().messages().get(
            userId="me", id=msg_ref["id"], format="full"
        ).execute()

        # Filter by exact timestamp
        internal_date_ms = int(msg.get("internalDate", 0))
        msg_time = datetime.fromtimestamp(internal_date_ms / 1000, tz=timezone.utc)
        if msg_time < cutoff:
            continue

        plain, html = _decode_part(msg["payload"])

        # Extract job IDs from both HTML hrefs and plain text
        job_ids = set()
        job_ids.update(_extract_job_ids_from_html(html))
        job_ids.update(_extract_job_ids_from_text(plain))
        job_ids.update(_extract_job_ids_from_text(html))  # also scan raw HTML text

        # Convert job IDs to clean canonical URLs
        clean_urls = [
            f"https://www.linkedin.com/jobs/view/{job_id}"
            for job_id in job_ids
        ]
        all_urls.update(clean_urls)
        logger.info(f"Email {msg_ref['id']}: found {len(clean_urls)} job URLs")

    unique_urls = list(all_urls)
    logger.info(f"Total unique job URLs found: {len(unique_urls)}")
    return unique_urls
