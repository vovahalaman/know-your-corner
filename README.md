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
3. Ask the team for the Gotham Pro font files (`gothampro.woff2`, `gothampro_medium.woff2`, `gothampro_bold.woff2`) and put them in `frontend/public/fonts/`. The font is paid, so it is not in this repository. Without it the page uses another font.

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

## Online version

The app runs on Google Cloud Run in Madrid: https://knowyourcorner.cloud.run

`git push` does not update it. After testing your changes, run this in the project folder. You need access to the Google Cloud project `know-your-corner` and the font files:

```bash
gcloud run deploy know-your-corner --source . --region europe-southwest1 --project know-your-corner
```

- Cloud Run keeps the settings from the last time. The passwords are in Secret Manager, not in `.env`.
- Questions per day: 20 for guests, 50 for logged-in users, 500 for everyone together. The numbers are in `know_your_corner/api.py`.
- The online app and your computer use the same database if they have the same `MONGO_URI`.

- Before the first upload, put a contact address in `CONTACT` in `frontend/src/Legal.tsx`. Without it the build stops, because the law requires one.
- What we store about visitors, and what to do when someone asks about it: [PRIVACY.md](PRIVACY.md).

## Where things are

- `frontend/src/`: the page (React)
- `know_your_corner/api.py`: what the page talks to (FastAPI)
- `know_your_corner/agent.py`, `tools.py`, `prompts.py`: the guide itself (Gemini)
- `know_your_corner/contract.py`: the contract check, with its rules in `data/contract_rules.json`
- `data/`: neighborhoods, costs, commutes, safety, residences

Before you push a change to the page, check that it builds: `npm --prefix frontend run build`

Journey times from [Transitous](https://transitous.org/sources/), map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
