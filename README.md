# PM-USP CSSS Scholarship Voice Navigator

Voice-first eligibility and application guide for the **PM-USP Central Sector Scheme of Scholarship for College and University Students (CSSS)** on the National Scholarship Portal (`scholarships.gov.in`).

## Overview
- **Deterministic Rules (`rules/rules.yaml` + `src/engine/`)**: Evaluates Fresh and Renewal eligibility, handles the AY 2026-27 `student_FAQ.pdf` Q3 vs `FAQ_DOHE_CSSS.pdf` Q1 rule conflict via official escalation rather than guessing, and builds document checklists.
- **Grounded Retrieval (`src/retrieval/`)**: TF-IDF index over the 4 official scheme PDFs (`info_pack/`) returning exact citations (`filename`, `FAQ Q#`, `page`).
- **Privacy Guardrails (`src/safety/guardrails.py`)**: Strips 12-digit Aadhaar numbers, OTPs, and bank account numbers before storage or LLM calls.
- **Voice & Web UI (`app/static/`, `src/voice/`, `src/api/main.py`)**: Browser SpeechRecognition for Hindi/Hinglish/English mic input, optional `edge-tts` audio replies with Audio On/Off toggle, and a FastAPI backend with deterministic fallback extraction.

## Setup
```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run
```bash
# 1. Run tests
python -m pytest -v

# 2. Start local server
uvicorn src.api.main:app --reload
```
Open `http://127.0.0.1:8000` in Chrome or Edge.
