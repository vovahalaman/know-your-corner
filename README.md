# Know Your Corner

[![CI](https://github.com/vovahalaman/know-your-corner/actions/workflows/ci.yml/badge.svg)](https://github.com/vovahalaman/know-your-corner/actions/workflows/ci.yml)

An AI guide for university students and newcomers deciding where to live in Lisbon and the surrounding area. Know Your Corner combines curated neighborhood data, door-to-door public transport commute times, safety and living-cost facts, deterministic Portuguese rental contract checks, and offline Portuguese tenant-law lookup.

---

## Features

- **Neighborhood & commute recommendations:** Filter Lisbon-area neighborhoods by campus, monthly room rent budget, Lisbon Metro line, and lifestyle tags, ranked by weekday 08:00–09:00 door-to-door public transport commute times, with interactive `pydeck` maps in chat.
- **Student residences, living costs & safety:** Sourced prices for public/private residences, transport passes (including Sub23), typical utility bills, and area-type safety notes (never ranking neighborhoods by safety).
- **Rental contract review (PDF):** Gemini extracts structured facts from an uploaded PDF (`store=False`), and deterministic Python rules in `know_your_corner/contract.py` check deposit caps, advance rent, late fees, notice periods, subletting, and missing clauses against Portuguese law.
- **Portuguese tenant-law search:** Offline keyword search (`search_tenant_law`) over curated Código Civil, NRAU, DL n.º 160/2006, and Finanças passages with exact article citations and Diário da República links.
- **Optional accounts & memory:** Sign in with Google via Streamlit OAuth to save chat history, neighborhood shortlists, and user preferences (`campus`, `budget`, `lifestyle`) in MongoDB Atlas. Destructive actions (`remove_from_shortlist`, `forget_profile`) require explicit user confirmation.

---

## Architecture

```text
app.py                      # Streamlit chat UI, pydeck maps, Google OAuth, PDF consent flow
know_your_corner/
├── agent.py                # Agent loop (handle, confirm, confirmation pause/resume, map pins)
├── llm.py                  # Google Gemini Interactions API client (streaming + PDF extraction)
├── tools.py                # All agent tools, validation (check), confirmation (ASK_FIRST)
├── schemas.py              # Pydantic models for data, contracts, and tool arguments
├── store.py                # Cached offline JSON loaders and keyword/commute lookups
├── contract.py             # Deterministic Portuguese lease rule engine and report builder
├── prompts.py              # System prompt, contract extraction prompt, XML tag escaping
├── db.py                   # MongoDB Atlas persistence (chats, shortlists, user profiles)
├── tracing.py              # Optional Langfuse tracing (no-op when keys are unset)
└── config.py               # Environment variable loading (.env)
data/                       # Curated JSON datasets + build scripts in data/scripts/
tests/                      # Offline pytest suite (no live Gemini, MongoDB, or Langfuse calls)
docs/TOOLS.md               # Reference for every tool in know_your_corner/tools.py
```

---

## Prerequisites

- **Python 3.14** (`.python-version`)
- **[uv](https://docs.astral.sh/uv/)** package manager
- **Google Gemini API key** (`GOOGLE_API_KEY`) — or Vertex AI credentials (`GOOGLE_GENAI_USE_VERTEXAI=True`)
- **Optional:**
  - **MongoDB Atlas** (`MONGO_URI`) for persistent chats, shortlists, and profiles
  - **Langfuse** (`LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`) for trace observability
  - **Google OAuth** in `.streamlit/secrets.toml` for user login

---

## Running Locally

1. **Install dependencies:**
   ```bash
   uv sync
   ```

2. **Configure environment variables:**
   Copy `.env.example` to `.env` and fill in your keys:
   ```bash
   cp .env.example .env
   ```
   Minimum required to run as a guest:
   ```env
   GOOGLE_API_KEY=your-gemini-api-key
   ```
   To enable logged-in accounts (saved chats, shortlist, user memory), also set `MONGO_URI` in `.env` and configure Streamlit's `[auth]` section in `.streamlit/secrets.toml`:
   ```toml
   [auth]
   redirect_uri = "http://localhost:8501/oauth2callback"
   cookie_secret = "change-me-to-a-long-random-string"
   client_id = "your-google-oauth-client-id"
   client_secret = "your-google-oauth-client-secret"
   server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
   ```

3. **Start the app:**
   ```bash
   uv run streamlit run app.py
   ```

4. *(Optional)* **Test your MongoDB connection:**
   ```bash
   uv run python -m know_your_corner.db
   ```

---

## Tests & Linting

All tests run completely offline without API keys or a database connection:

```bash
uv run ruff check .
uv run pytest
```

GitHub Actions CI (`.github/workflows/ci.yml`) runs both commands automatically on every push and pull request to `master`.

---

## Data & Scripts

The JSON datasets in `data/` are committed so the app works offline out of the box. Scripts under `data/scripts/` regenerate derived data when needed:
- `data/scripts/build_tenant_law.py` → builds `data/tenant_law.json`
- `data/scripts/build_commute_matrix.py` → builds `data/commutes.json` using `r5py` and Transitous GTFS feeds

---

## Team

- **Volodymyr Khalaman** — Full-stack, UI/UX, MongoDB, contract rule engine
- **Martin Rodriguez** — Data science, AI, tenant-law search, testing & CI
- **Nick Hülsmeyer** — Scrum Master, architecture, agent loop, prompts & tools

License: [MIT](LICENSE)
