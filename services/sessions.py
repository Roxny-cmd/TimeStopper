import json
from pathlib import Path

SESSION_FILE = Path(__file__).resolve().parent.parent / ".session.json"


def save_session(user_id):
    with open(SESSION_FILE, "w", encoding="utf-8") as file:
        json.dump({"user_id": user_id}, file)


def load_session():
    if not SESSION_FILE.exists():
        return None

    try:
        with open(SESSION_FILE, "r", encoding="utf-8") as file:
            return json.load(file).get("user_id")
    except (OSError, ValueError, AttributeError):
        return None


def clear_session():
    if SESSION_FILE.exists():
        SESSION_FILE.unlink()