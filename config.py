import os
import streamlit as st

def _get_secret(key: str, default: str = "") -> str:
    # 1. Check Streamlit Cloud Secrets first
    try:
        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    # 2. Check environment variables
    env_val = os.environ.get(key, "").strip()
    if env_val:
        return env_val
    return default

COMPANY_NAME = "R K VISTA REALITY"
TAGLINE = "Noida | Greater Noida | Greater Noida West"
DB_PATH = "database/real_estate.db"

# Secrets loaded safely from Streamlit Cloud Secrets (or local environment)
TELEGRAM_BOT_TOKEN = _get_secret("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = _get_secret("TELEGRAM_CHAT_ID", "")
GEMINI_API_KEY = _get_secret("GEMINI_API_KEY", "")