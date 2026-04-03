"""
Webhook Server (FastAPI)
------------------------
Receives incoming WhatsApp messages from Twilio and triggers the pipeline.
Also exposes a /run endpoint for manual HTTP triggers.

This is the foundation for the future UI dashboard API.

To run: uvicorn webhook:app --host 0.0.0.0 --port 8000

To expose locally for Twilio: use ngrok
  ngrok http 8000
  Then set Twilio sandbox webhook URL to: https://xxxx.ngrok.io/whatsapp
"""

import logging
import threading

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import PlainTextResponse

import config
from agents.notifier_agent import is_trigger_message, send_message
from orchestrator import run_all_pipelines

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Job Agent API")

# Track if a pipeline is already running to prevent duplicate runs
_pipeline_lock = threading.Lock()
_pipeline_running = False


def _run_pipeline_background(trigger: str):
    global _pipeline_running
    try:
        run_all_pipelines(trigger=trigger)
    finally:
        _pipeline_running = False


@app.post("/whatsapp", response_class=PlainTextResponse)
async def whatsapp_webhook(
    Body: str = Form(...),
    From: str = Form(...),
):
    """
    Twilio sends POST requests here when you receive a WhatsApp message.
    Set this URL in Twilio Console > Messaging > Sandbox > When a message comes in.
    """
    global _pipeline_running
    logger.info(f"WhatsApp message from {From}: {Body!r}")

    # Only accept messages from your own number
    if From != config.TWILIO_WHATSAPP_TO:
        logger.warning(f"Ignored message from unknown sender: {From}")
        return ""

    if is_trigger_message(Body):
        if _pipeline_running:
            send_message("[Job Agent] Pipeline already running, please wait.")
            return ""

        with _pipeline_lock:
            if _pipeline_running:
                send_message("[Job Agent] Pipeline already running, please wait.")
                return ""
            _pipeline_running = True

        send_message("[Job Agent] Starting pipeline now... I'll message you when done.")
        thread = threading.Thread(
            target=_run_pipeline_background,
            args=("whatsapp",),
            daemon=True,
        )
        thread.start()
    else:
        send_message(
            "[Job Agent] Commands:\n"
            "• 'run' — fetch and summarize new jobs\n"
            "• 'run jobs' — same as above"
        )

    return ""


@app.post("/run")
async def manual_run():
    """HTTP endpoint to trigger the pipeline manually (for testing)."""
    global _pipeline_running

    if _pipeline_running:
        raise HTTPException(status_code=409, detail="Pipeline already running")

    with _pipeline_lock:
        if _pipeline_running:
            raise HTTPException(status_code=409, detail="Pipeline already running")
        _pipeline_running = True

    thread = threading.Thread(
        target=_run_pipeline_background,
        args=("http",),
        daemon=True,
    )
    thread.start()
    return {"status": "started", "trigger": "http"}


@app.get("/status")
async def status():
    """Check if pipeline is currently running."""
    return {"running": _pipeline_running}


@app.get("/health")
async def health():
    return {"status": "ok"}
