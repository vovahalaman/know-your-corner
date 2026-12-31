# Know Your Corner

A chat guide for students moving to Lisbon. It finds neighborhoods by campus and budget, shows them on a map, and checks rental contracts (PDF) against Portuguese law. A student project at NOVA IMS. Contract checks are not legal advice.

## Set up once

You need [uv](https://docs.astral.sh/uv/) and Node 22.12 or newer.

1. Install everything:

   ```bash
   uv sync
   npm --prefix frontend install
   ```

2. Copy `.env.example` to `.env` and fill in the values as `NAME=value`. Only `GOOGLE_API_KEY` is required. Never commit `.env`.
3. Ask the team for the Gotham Pro font files (`gothampro.ttf`, `gothampro_medium.ttf`, `gothampro_bold.ttf`) and put them in `frontend/public/fonts/`. The font is paid, so it is not in this repository. Without it the page uses another font.

## Run

Use two terminals, both in the project folder:

```bash
uv run uvicorn know_your_corner.api:app --reload --reload-dir know_your_corner
```

```bash
npm --prefix frontend run dev
```

Open http://localhost:5173.

The older Streamlit version still works: `uv run streamlit run app.py`. Its login settings are separate, see `.streamlit/secrets.toml.example`.

## Google login (optional)

Without login you can chat, but chats and places are not saved. To turn it on:

1. Fill in `MONGO_URI`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` and `SESSION_SECRET` in `.env`.
2. In Google Cloud Console, add `http://localhost:5173/api/auth/callback` to the login client's authorized redirect URIs.
3. Restart the first terminal.

## Where things are

- `frontend/src/`: the page (React)
- `know_your_corner/api.py`: what the page talks to (FastAPI)
- `know_your_corner/agent.py`, `tools.py`, `prompts.py`: the guide itself (Gemini)
- `know_your_corner/contract.py`: the contract check, with its rules in `data/contract_rules.json`
- `data/`: neighborhoods, costs, commutes, safety, residences

Before you push a change to the page, check that it builds: `npm --prefix frontend run build`

Journey times from [Transitous](https://transitous.org/sources/), map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
