"""
Notifier Agent
--------------
Sends a WhatsApp summary message via Twilio after a pipeline run.
Also handles incoming WhatsApp trigger messages.
"""

import logging

from twilio.rest import Client

import config

logger = logging.getLogger(__name__)

_twilio = Client(config.TWILIO_ACCOUNT_SID, config.TWILIO_AUTH_TOKEN)


def send_run_summary(
    jobs_found: int,
    jobs_written: int,
    errors: int,
    trigger: str = "scheduled",
) -> bool:
    """
    Send a WhatsApp summary message after a pipeline run.
    Returns True if message sent successfully.
    """
    if jobs_found == 0:
        body = (
            f"[Job Agent] {trigger.capitalize()} run complete.\n"
            f"No new LinkedIn job alert emails found."
        )
    else:
        body = (
            f"[Job Agent] {trigger.capitalize()} run complete.\n"
            f"Jobs found: {jobs_found}\n"
            f"Written to Notion: {jobs_written}\n"
            f"Errors: {errors}"
        )

    try:
        message = _twilio.messages.create(
            from_=config.TWILIO_WHATSAPP_FROM,
            to=config.TWILIO_WHATSAPP_TO,
            body=body,
        )
        logger.info(f"WhatsApp notification sent: {message.sid}")
        return True
    except Exception as e:
        logger.error(f"Failed to send WhatsApp message: {e}")
        return False


def send_message(body: str) -> bool:
    """Send an arbitrary WhatsApp message (for errors, status, etc.)."""
    try:
        message = _twilio.messages.create(
            from_=config.TWILIO_WHATSAPP_FROM,
            to=config.TWILIO_WHATSAPP_TO,
            body=body,
        )
        logger.info(f"WhatsApp message sent: {message.sid}")
        return True
    except Exception as e:
        logger.error(f"Failed to send WhatsApp message: {e}")
        return False


def is_trigger_message(body: str) -> bool:
    """
    Check if an incoming WhatsApp message is a valid trigger command.
    Accepted: 'run', 'run jobs', 'fetch jobs', 'check jobs'
    """
    normalized = body.strip().lower()
    triggers = {"run", "run jobs", "fetch jobs", "check jobs", "go"}
    return normalized in triggers
