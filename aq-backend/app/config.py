import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    MODELS_DIR = os.getenv("MODELS_DIR", "models")
    SEQ_LEN_GRU = int(os.getenv("SEQ_LEN_GRU", 24))
    SEQ_LEN_LSTM = int(os.getenv("SEQ_LEN_LSTM", 24))
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

    # Gemini — the key lives ONLY in aq-backend/.env (git-ignored) and is never
    # sent to the browser. The frontend talks to this backend, which calls Gemini.
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-latest").strip()
    GEMINI_TIMEOUT_S = float(os.getenv("GEMINI_TIMEOUT_S", 60))
    # How long a location's prediction is reused before calling Gemini again.
    INSIGHT_CACHE_TTL_S = int(os.getenv("INSIGHT_CACHE_TTL_S", 900))
    # Skip loading the TensorFlow GRU models at startup (they are optional).
    LOAD_ML_MODELS = os.getenv("LOAD_ML_MODELS", "true").lower() in ("1", "true", "yes")

settings = Settings()

# Feature order MUST match your training notebooks exactly.
# Edit this list to match the exact columns used when you trained each model.
FEATURE_ORDER = [
    "temperature", "humidity", "wind_speed", "pressure",
    "pm25_lag1", "pm10_lag1", "no_lag1", "no2_lag1",
    "so2_lag1", "co_lag1", "o3_lag1", "nh3_lag1", "benzene_lag1",
]

MODEL_REGISTRY = {
    "benzene": {"type": "linear", "dir": "benzene"},
    "co": {"type": "gru", "dir": "co"},
    "nh3": {"type": "linear", "dir": "nh3"},
    "no": {"type": "gru", "dir": "no"},
    "no2": {"type": "gru", "dir": "no2"},
    "o3": {"type": "gru", "dir": "o3"},
    "pm10": {"type": "gru", "dir": "pm10"},
    "pm25": {"type": "gru", "dir": "pm25"},
    "so2": {"type": "gru", "dir": "so2"},
}

MODEL_TYPE_LABEL = {"linear": "Linear Regression", "gru": "GRU", "lstm": "LSTM"}
