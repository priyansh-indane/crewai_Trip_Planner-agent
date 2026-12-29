# AI Trip Planner Agent

A full-stack **CrewAI** + **FastAPI** web app that turns a trip brief into a structured, day-by-day itinerary with live web search, real-time progress streaming, an interactive map, PDF-over-email delivery, and Google Calendar export.

![AI Trip Planner Dashboard](assets/1.png)

<details>
<summary><strong>📸 View more screenshots (Overview, Itinerary, Budget &amp; Tips)</strong></summary>

![Trip Overview & Stays](assets/2.png)
![Day-by-Day Itinerary](assets/3.png)
![Budget Summary & Tips](assets/4.png)

</details>

## Features

- **Multi-Agent Crew (`crew.py`)** — Three sequential CrewAI agents (**Researcher → Optimizer → Writer**) with optional **Serper / Tavily** live web search and typed **Pydantic** outputs (`TripPlan`, `MapLocation`).
- **Real-Time Streaming (SSE)** — Streams live agent progress (`1. Researcher` → `2. Optimizer` → `3. Writer`) over `POST /plan/stream` with a **Cancel** button (`AbortController`).
- **Interactive Map & Routes** — Plots stays and attractions on **Leaflet + OpenStreetMap** with day filter pills, a toggleable **Show Routes** button (**OSRM** real street routing), Google Maps links, and Nominatim geocoding fallback.
- **Smart UI** — Single-file frontend (`static/index.html`) with city/state/country autocomplete (**Photon**), dark/light mode toggle, saved trips (`localStorage`), collapsible day cards, toast notifications, and back-to-top button.
- **Export & Share (0 Extra Tokens)** — Copy, download `.md`, print/PDF, send formatted **PDF via SMTP email**, or open in **Google Calendar**.
- **Multi-Currency Budgets** — Supports `INR`, `USD`, `EUR`, `GBP`, `JPY`, `AED`, `SGD`, `AUD`, and `CAD`.

## Quick Start

```powershell
# 1. Install dependencies (Python >= 3.12, uv)
uv sync

# 2. Copy .env.example to .env and add your keys
copy .env.example .env

# 3. Start the web app
uv run uvicorn api:app --reload
```

Open **http://127.0.0.1:8000** (or run the standalone CLI with `uv run python main.py`).

## Environment Variables (`.env`)

| Variable | Required | Purpose |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | Yes | Google Gemini API key |
| `GEMINI_MODEL` | No | Override default model (e.g. `gemini/gemini-3.8-flash`) |
| `SERPER_API_KEY` / `TAVILY_API_KEY` | No | Enable live web search on the Researcher agent |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | No | Enable PDF email delivery (Gmail requires an App Password) |

## Project Structure

- `crew.py` — Shared CrewAI pipeline, Pydantic schemas, model & search tool config
- `api.py` — FastAPI server (`GET /health`, `POST /plan`, `POST /plan/stream`, `POST /email`)
- `main.py` — Standalone CLI script reusing `crew.py`
- `static/index.html` — Self-contained frontend (HTML, CSS, JS, Leaflet, OSRM, html2pdf)
- `.env.example` — Environment variable template

## Tech Stack

`Python` · `CrewAI` · `FastAPI` · `Pydantic` · `Google Gemini` · `Serper / Tavily` · `Leaflet / OpenStreetMap / OSRM` · `Photon` · `SSE` · `SMTP` · `html2pdf.js`
