
import re
import bcrypt

from database.db import get_session
from database.models import User


def validate_password(password: str) -> tuple[bool, str]:
    """Проверяет сложность пароля."""

    if len(password) < 8:
        return False, "Пароль должен содержать минимум 8 символов."
    if not re.search(r"[A-ZА-ЯЁ]", password):
        return False, "Добавь хотя бы одну заглавную букву."
    if not re.search(r"[a-zа-яё]", password):
        return False, "Добавь хотя бы одну строчную букву."
    if not re.search(r"\d", password):
        return False, "Добавь хотя бы одну цифру."
    if not re.search(r"[^a-zA-Zа-яА-ЯёЁ0-9]", password):
        return False, "Добавь хотя бы один специальный символ."
    if len(password.encode("utf-8")) > 72:
        return False, "Пароль слишком длинный (максимум 72 байта)."
    return True, "Пароль надёжный!"


def register_user(username: str, password: str) -> int:
    """Регистрирует нового пользователя."""

    username = username.strip()

    if len(username) < 3:
        raise ValueError("Логин должен содержать минимум 3 символа.")
    if len(username) > 100:
        raise ValueError("Логин слишком длинный.")
    is_valid, message = validate_password(password)
    if not is_valid:
        raise ValueError(message)
    password_hash = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    db = get_session()

    try:
        existing_user = db.query(User).filter_by(
            username=username
        ).first()

        if existing_user:
            raise ValueError("Такой логин уже существует.")

        user = User(
            username=username,
            password_hash=password_hash
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        return user.id

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def login_user(username: str, password: str):
    """Проверяет данные пользователя при входе."""

    db = get_session()

    try:
        user = db.query(User).filter_by(
            username=username.strip()
        ).first()

        if user is None or not user.password_hash:
            return None

        if not bcrypt.checkpw(
            password.encode("utf-8"),
            user.password_hash.encode("utf-8")
        ):
            return None

        return {
            "id": user.id,
            "username": user.username
        }

    finally:
        db.close()
