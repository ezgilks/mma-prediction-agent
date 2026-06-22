# MMA Fight Prediction Agent

An AI agent that predicts UFC fight outcomes by autonomously scraping fighter data and reasoning about stylistic matchups using Claude's tool-use API.

## Demo

Enter two fighters → the agent scrapes Wikipedia for both fighters, reasons about their records, styles, and recent form, then returns a structured prediction with confidence and analysis.

![MMA Prediction Agent](docs/demo.png)

## How It Works

The core is an **agentic tool-use loop**: rather than a single LLM call, the agent decides which tools to call, receives their results, and reasons iteratively before producing a final structured prediction.

```
POST /matchups/predict
        │
        ▼
  Fighter Service         ← scrapes Wikipedia, caches in SQLite
  (both fighters)
        │
        ▼
  Anthropic Tool-Use Loop
  ┌─────────────────────┐
  │ search_fighter_stats │  ← tool: fetch cached stats from DB
  │ analyze_matchup      │  ← tool: compare styles and records
  │ calculate_probs      │  ← tool: produce confidence score
  └─────────────────────┘
        │ stop_reason = "end_turn"
        ▼
  Structured Prediction   ← winner, method, confidence, reasoning
        │
        ▼
  Persist to SQLite       ← track history and accuracy over time
```

## Tech Stack

**Backend**
- Python 3.12, FastAPI (async)
- SQLAlchemy 2.0 async ORM + aiosqlite
- Anthropic SDK — tool-use loop (`claude-sonnet-4-6`)
- httpx + BeautifulSoup — async Wikipedia scraping with DB caching

**Frontend**
- React 18, Vite, Tailwind CSS
- Axios

## Project Structure

```
backend/
├── agent/
│   ├── client.py      # Anthropic async client (singleton)
│   ├── loop.py        # tool-use loop — iterates until end_turn
│   ├── tools.py       # tool schemas + dispatch handlers
│   └── prompts.py     # system prompt + user message builder
├── models/
│   ├── fighter.py     # Fighter ORM model
│   └── prediction.py  # Prediction ORM model (FK to fighters)
├── routers/
│   ├── fighters.py    # GET/DELETE /fighters
│   ├── matchups.py    # POST /matchups/predict, GET /matchups/accuracy
│   └── predictions.py # GET/PATCH /predictions
├── services/
│   ├── fighter_service.py    # scrape + cache logic
│   ├── prediction_service.py # orchestrates agent + DB writes
│   └── accuracy_service.py   # prediction accuracy stats
├── config.py          # pydantic-settings (typed env config)
├── database.py        # async engine, session factory, Base
└── main.py            # FastAPI app + lifespan

frontend/
└── src/
    ├── api/client.js          # axios instance
    ├── components/
    │   ├── MatchupForm.jsx    # fighter inputs + loading state
    │   └── PredictionCard.jsx # result display with confidence bar
    └── App.jsx
```

## Running Locally

**Prerequisites:** Python 3.12+, Node 18+

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # add your ANTHROPIC_API_KEY
python init_db.py             # create SQLite tables
uvicorn main:app --reload

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

## Key Engineering Decisions

**Async throughout** — FastAPI, SQLAlchemy, and httpx are all async. A prediction request scrapes two Wikipedia pages and calls the Anthropic API concurrently without blocking the event loop.

**Fighter data is cached in SQLite** — Wikipedia is only scraped once per fighter per 24 hours. The agent's tool handlers hit the DB, not the live web, keeping prediction latency low on repeat requests.

**Tool-use loop, not a single prompt** — the agent calls `search_fighter_stats` → `analyze_matchup` → `calculate_probabilities` in sequence, with each tool result feeding the next reasoning step. This mirrors how a real analyst would work through a matchup.

**Mock agent mode** — `MOCK_AGENT=true` in `.env` returns a deterministic fake prediction (seeded by fighter names) without calling the API. Useful for frontend development and testing.

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/matchups/predict` | Run full agent prediction |
| `GET` | `/matchups/accuracy` | Prediction accuracy stats |
| `GET` | `/fighters/{name}` | Fetch + cache fighter stats |
| `GET` | `/predictions/` | List all predictions |
| `PATCH` | `/predictions/{id}/result` | Record actual fight outcome |

Interactive docs: http://localhost:8000/docs
