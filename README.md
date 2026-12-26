# AI Trip Planner Agent

A multi-agent **CrewAI** + **FastAPI** web app that turns a trip brief into a structured, day-by-day travel itinerary with live web search, configurable currency budgets, real-time streaming progress, and an interactive map.

## Features

- **Multi-Agent Pipeline** — Three specialized CrewAI agents collaborate in sequence:
  - **Researcher** — Finds stays and attractions (uses **Serper** or **Tavily** live web search when configured).
  - **Optimizer** — Plans efficient day-wise routes and cost estimates in your chosen currency (`INR`, `USD`, `EUR`, `GBP`, `JPY`, `AED`, `SGD`, `AUD`, `CAD`).
  - **Writer** — Produces a typed **Pydantic** `TripPlan` schema rendered into clean tables, day cards, and exportable Markdown.
- **Real-Time Progress Streaming (SSE)** — Streams live agent stage updates (`1. Researcher` → `2. Optimizer` → `3. Writer`) from FastAPI to the browser.
- **Interactive Live Map** — Plots recommended stays and attractions on a **Leaflet + OpenStreetMap** map with popups and direct Google Maps links (with automatic Nominatim geocoding fallback).
- **Single-File Polished UI** — Responsive glassmorphism frontend with dark/light mode, copy, `.md` download, and print/PDF support.

## Quick Start

1. **Install dependencies** (requires Python `>=3.12` and `uv`):
   ```powershell
   uv sync
   ```

2. **Configure environment variables**:
   Copy `.env.example` to `.env` and add your API key:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini/gemini-3.8-flash   # optional
   SERPER_API_KEY=                        # optional (live web search)
   TAVILY_API_KEY=                        # optional (alternative web search)
   ```

3. **Run the web app**:
   ```powershell
   uv run uvicorn api:app --reload
   ```
   Open **http://127.0.0.1:8000** in your browser.

4. **Or run the CLI script**:
   ```powershell
   uv run python main.py
   ```

## Project Structure

- `crew.py` — Shared CrewAI pipeline, Pydantic schemas (`TripRequest`, `TripPlan`, `MapLocation`), model config, and search tool loader.
- `api.py` — FastAPI server with `GET /health`, `POST /plan`, and SSE streaming `POST /plan/stream`.
- `main.py` — Standalone CLI example reusing `crew.py`.
- `static/index.html` — Self-contained frontend (HTML, CSS, JS, and Leaflet map).
- `.env.example` — Template for required and optional environment variables.

## Tech Stack

`Python` · `CrewAI` · `FastAPI` · `Pydantic` · `Google Gemini` · `Serper / Tavily` · `Leaflet & OpenStreetMap` · `Server-Sent Events`
