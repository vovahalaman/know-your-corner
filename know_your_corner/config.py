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
