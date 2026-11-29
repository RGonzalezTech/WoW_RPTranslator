"""RP Translator — settings persistence and API key validation."""

import json
import os

from rp_translator.data.database import _app_dir


# ── Settings ──────────────────────────────────────────────────────────────────

def _settings_path():
    return os.path.join(_app_dir(), "settings.json")


DEFAULT_SETTINGS = {
    "hotkey": "<ctrl>+<shift>+t",
    "always_on_top": False,
}


def load_settings():
    """Load settings from settings.json, returning defaults if missing."""
    path = _settings_path()
    if not os.path.exists(path):
        return dict(DEFAULT_SETTINGS)
    with open(path, "r") as f:
        data = json.load(f)
    # Merge with defaults so new keys appear automatically
    merged = dict(DEFAULT_SETTINGS)
    merged.update(data)
    return merged


def save_settings(settings):
    """Write settings dict to settings.json."""
    with open(_settings_path(), "w") as f:
        json.dump(settings, f, indent=2)


# ── API Key ───────────────────────────────────────────────────────────────────

README_URL = "https://github.com/RGonzalezTech/rp_translator#api-key-setup"


def check_api_key():
    """Return an error message if OPENROUTER_API_KEY is not set, else None."""
    if not os.environ.get("OPENROUTER_API_KEY", ""):
        return (
            "OPENROUTER_API_KEY environment variable is not set.\n\n"
            "Set it to your OpenRouter API key, then restart the app.\n\n"
            f"See instructions: {README_URL}"
        )
    return None
