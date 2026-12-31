"""Settings: the only module that reads the environment."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
# Google Cloud (Vertex AI) instead of the AI Studio key: signs in with gcloud, not GOOGLE_API_KEY
USE_VERTEXAI = os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "").strip().lower() in ("true", "1")
GOOGLE_CLOUD_PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT")
GOOGLE_CLOUD_LOCATION = os.getenv("GOOGLE_CLOUD_LOCATION", "eu")  # Interactions API: global, us or eu
MODEL = "gemini-3.5-flash-lite"
MONGO_URI = os.getenv("MONGO_URI")
ONLINE = "K_SERVICE" in os.environ  # Google Cloud Run sets this. Turns on the daily limits and the https-only cookie
# Google login of the React page. Without these three, everyone is a guest.
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
SESSION_SECRET = os.getenv("SESSION_SECRET")  # signs the login cookie: whoever knows it can log in as anyone
