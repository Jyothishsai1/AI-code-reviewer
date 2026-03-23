# AI Code Reviewer

A small, production-minded stack that reviews source code with OpenAI: it returns **issues**, **suggestions**, a **refactored** version when appropriate, and a **0–10 quality score**. The **FastAPI** backend exposes a JSON API; the **Streamlit** frontend provides a simple paste-and-review workflow.

## Features

- **POST `/review`** — Accepts code as JSON and returns structured review data.
- **OpenAI integration** — Uses `gpt-4o-mini` by default (configurable via `OPENAI_MODEL`).
- **Robust error handling** — Rate limits, connection failures, and API errors surface as clear HTTP errors.
- **Streamlit UI** — Text area, **Review Code** button, and formatted sections for score, issues, suggestions, and refactored code.
- **Environment-based secrets** — API key loaded with `python-dotenv`; no hardcoded keys.

## Project structure

```
ai-code-reviewer/
├── backend/
│   ├── main.py       # FastAPI app and /review route
│   ├── reviewer.py   # OpenAI client and prompt logic
├── frontend/
│   ├── app.py        # Streamlit UI
├── requirements.txt
├── .env              # Local secrets (create / fill OPENAI_API_KEY)
└── README.md
```

## Prerequisites

- Python 3.10+
- An [OpenAI API key](https://platform.openai.com/api-keys)

## Setup

1. **Create a virtual environment** (recommended):

   ```bash
   cd ai-code-reviewer
   python3 -m venv .venv
   source .venv/bin/activate   # Windows: .venv\Scripts\activate
   ```

2. **Install dependencies**:

   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment**:

   Edit `.env` in the project root and set:

   ```env
   OPENAI_API_KEY=sk-...
   ```

   Optionally set `OPENAI_MODEL` or `API_BASE_URL` (for Streamlit if the API is not on `http://127.0.0.1:8000`).

## Running the application

**Terminal 1 — Backend**

```bash
cd ai-code-reviewer
source .venv/bin/activate
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — Frontend**

```bash
cd ai-code-reviewer
source .venv/bin/activate
streamlit run frontend/app.py
```

Open the Streamlit URL shown in the terminal (usually `http://localhost:8501`), paste code, and click **Review Code**.

## API usage (example)

**Request**

```bash
curl -s -X POST http://127.0.0.1:8000/review \
  -H "Content-Type: application/json" \
  -d '{"code": "def add(a,b): return a+b"}'
```

**Response shape**

```json
{
  "score": 7.5,
  "issues": ["..."],
  "suggestions": ["..."],
  "refactored_code": "..."
}
```

**Health check**

```bash
curl -s http://127.0.0.1:8000/health
```

## Notes

- Keep `.env` out of git; add `.env` to `.gitignore` in your own repository.
- Long reviews may take up to ~2 minutes; the Streamlit client uses a 120s timeout.
