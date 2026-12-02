# CapstoneProject2
AI-Powered Text Summarizer Web Application
# TXT Summarizer (Flask + Groq)

Upload a `.txt` file and get an LLM-generated summary.

## Setup
```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # then paste your key from https://console.groq.com/keys
python app.py
```
Open http://127.0.0.1:5000

## How it works
1. `POST /` receives the uploaded file (`.txt` only, max 2 MB) and decodes it (UTF-8, UTF-16, or Latin-1 fallback).
2. Short files are sent to the Groq chat completions API in one request.
3. Long files are split into ~12,000-character chunks, each is summarized, and the partial summaries are merged into one final summary.
4. The summary is rendered on the page with word counts, a copy button, and a preview of the original text.

## Configuration
| Variable | Purpose | Default |
|---|---|---|
| `GROQ_API_KEY` | Your Groq API key (required) | – |
| `GROQ_MODEL` | Groq model name | `llama-3.3-70b-versatile` |

## Notes
- Never commit your `.env` file.
- For production, run with Gunicorn (`gunicorn app:app`) and set `debug=False`.
