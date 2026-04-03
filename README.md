# Job Agent Lite

A lightweight job hunting automation pipeline. Send `run` on WhatsApp → scrapes LinkedIn job alert emails → saves job links to Notion. No LLM required.

## How it works

```
WhatsApp "run" → Twilio → ngrok → FastAPI → Gmail → Playwright → Notion → WhatsApp summary
```

1. You send `run` to the Twilio sandbox number on WhatsApp
2. Email Agent fetches LinkedIn job alert emails from the last 72 hours
3. Scraper Agent visits each job URL and extracts title + company
4. Database Agent writes each job as a new page in Notion (deduped)
5. Notifier Agent sends a WhatsApp summary when done

## Setup

### 1. Prerequisites

- Python 3.11+
- [ngrok](https://ngrok.com) account (free)
- Twilio account with WhatsApp sandbox enabled
- Notion integration with a database
- Gmail account receiving LinkedIn job alerts
- Google Cloud project with Gmail API enabled

### 2. Install dependencies

```bash
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

### 3. Configure environment

Copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
```

```env
NOTION_TOKEN=your_notion_integration_token
NOTION_DATABASE_ID=your_notion_database_id

TWILIO_ACCOUNT_SID=your_twilio_account_sid
TWILIO_AUTH_TOKEN=your_twilio_auth_token
TWILIO_WHATSAPP_FROM=whatsapp:+14155238886
TWILIO_WHATSAPP_TO=whatsapp:+YOUR_NUMBER

GMAIL_ADDRESS=your_gmail@gmail.com
GMAIL_CREDENTIALS_FILE=client_secret_....json
GMAIL_TOKEN_FILE=gmail_token.json
```

### 4. Gmail OAuth

Place your `client_secret_...json` file (downloaded from Google Cloud Console) in the project root. On first run, a browser window will open for Google authorization. After that, `gmail_token.json` is saved automatically.

### 5. Notion database

Your Notion database needs these properties:
- `Title` — title
- `Agent Name` — rich text
- `Function Tag` — multi-select
- `Details` — rich text (stores the job URL)

## Running the service

### Step 1 — Activate venv and start the server
```bash
source venv/bin/activate
uvicorn webhook:app --host 0.0.0.0 --port 8000
```

### Step 2 — Expose locally with ngrok (new terminal tab)
```bash
ngrok http 8000
```

To get the full ngrok URL:
```bash
curl -s http://127.0.0.1:4040/api/tunnels | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['tunnels'][0]['public_url'])"
```

### Step 3 — Set Twilio webhook URL

In [Twilio Console](https://console.twilio.com) → Messaging → Try it out → Send a WhatsApp message → Sandbox settings:

Set **"When a message comes in"** to:
```
https://YOUR_NGROK_URL/whatsapp
```
Method: POST → Save

### Step 4 — Trigger via WhatsApp

Send any of these to `+1 415 523 8886` from your WhatsApp:
```
run
run jobs
fetch jobs
check jobs
```

You'll receive a confirmation message immediately, and a summary when done.

### Step 5 — Check Notion

New job pages will appear in your Notion database with title, company, and application link.

## Project structure

```
├── webhook.py              # FastAPI server — WhatsApp trigger endpoint
├── orchestrator.py         # Coordinates all agents in sequence
├── config.py               # Loads environment variables
├── requirements.txt
├── agents/
│   ├── email_agent.py      # Gmail → LinkedIn job URLs
│   ├── scraper_agent.py    # Playwright → title + company
│   ├── database_agent.py   # Writes jobs to Notion
│   └── notifier_agent.py   # WhatsApp notifications via Twilio
```

## Trigger words

| Message | Action |
|---------|--------|
| `run` | Fetch and save new jobs |
| `run jobs` | Same as above |
| `fetch jobs` | Same as above |
| `check jobs` | Same as above |
| anything else | Shows help message |
