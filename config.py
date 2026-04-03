import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]

NOTION_TOKEN = os.environ["NOTION_TOKEN"]
NOTION_DATABASE_ID = os.environ["NOTION_DATABASE_ID"]

TWILIO_ACCOUNT_SID = os.environ["TWILIO_ACCOUNT_SID"]
TWILIO_AUTH_TOKEN = os.environ["TWILIO_AUTH_TOKEN"]
TWILIO_WHATSAPP_FROM = os.environ["TWILIO_WHATSAPP_FROM"]
TWILIO_WHATSAPP_TO = os.environ["TWILIO_WHATSAPP_TO"]

GMAIL_ADDRESS = os.environ["GMAIL_ADDRESS"]
GMAIL_CREDENTIALS_FILE = os.environ["GMAIL_CREDENTIALS_FILE"]
GMAIL_TOKEN_FILE = os.environ["GMAIL_TOKEN_FILE"]

SCHEDULE_HOUR_1 = int(os.environ.get("SCHEDULE_HOUR_1", 7))
SCHEDULE_HOUR_2 = int(os.environ.get("SCHEDULE_HOUR_2", 19))
TIMEZONE = os.environ.get("TIMEZONE", "Asia/Taipei")

# LinkedIn job alert email sender (used to filter Gmail inbox)
LINKEDIN_EMAIL_SENDER = "jobalerts-noreply@linkedin.com"

# Claude model for summarization
CLAUDE_MODEL = "claude-haiku-4-5"  # fast + cheap for this task
