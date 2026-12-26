"""Portable paths and settings. Everything lives beside main.py."""
import json
import os
import secrets
import threading
from pathlib import Path

HOST, PORT = "127.0.0.1", 18432
ROOT = Path(os.environ.get("IELTS_HOME") or Path(__file__).resolve().parent.parent)
WEB_DIR = Path(__file__).resolve().parent.parent / "web"
DB_PATH = ROOT / "ielts_vocab.db"
AUDIO_DIR = ROOT / "audio_uk"
BACKUP_DIR = ROOT / "backups"
EXPORT_DIR = ROOT / "exports"
SETTINGS_PATH = ROOT / "settings.json"

DEFAULTS = {
    "theme": "dark",
    "lang": "en",
    "mode": "balanced",
    "fav_load": "all",
    "timer_mode": "pomodoro",
    "hotkey": "ctrl+alt+space",
    "api_token": "",
}
CHOICES = {
    "theme": {"dark", "light"},
    "lang": {"en", "zh"},
    "mode": {"balanced", "new_first", "review_low", "review_high", "favorites"},
    "fav_load": {"all", "low", "high"},
    "timer_mode": {"pomodoro", "elapsed"},
}
_lock = threading.RLock()


def ensure_dirs():
    for d in (ROOT, AUDIO_DIR, BACKUP_DIR, EXPORT_DIR):
        d.mkdir(parents=True, exist_ok=True)


def load_settings():
    with _lock:
        data = dict(DEFAULTS)
        try:
            data.update(json.loads(SETTINGS_PATH.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
        if not data["api_token"]:
            data["api_token"] = secrets.token_urlsafe(24)
            _write(data)
        return data


def save_settings(changes):
    with _lock:
        data = load_settings()
        for key, value in changes.items():
            if key not in DEFAULTS or key == "api_token" or not isinstance(value, str):
                continue
            if key in CHOICES and value not in CHOICES[key]:
                continue
            data[key] = value
        _write(data)
        return data


def _write(data):
    ensure_dirs()
    tmp = SETTINGS_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, SETTINGS_PATH)
