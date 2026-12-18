"""Магазин наград: каталог, покупка и история покупок."""

from database import db


DEFAULT_REWARDS = (
    ("Тёмная тема", "Дополнительная тёмная тема оформления TimeQuest.", 100),
    ("Светлая тема", "Дополнительная светлая тема оформления TimeQuest.", 100),
    ("Аватар: лиса", "Новый аватар профиля.", 150),
    ("Аватар: сова", "Новый аватар профиля.", 150),
    ("Значок: ранняя птица", "Значок за продуктивные утренние часы.", 200),
    ("Значок: мастер фокуса", "Значок за серию успешных дней.", 300),
)


def ensure_default_rewards() -> int:
    """Наполняет каталог наградами по умолчанию, если он пуст.

    Возвращает количество добавленных наград.
    """
    if db.list_rewards():
        return 0

    created = 0
    for name, description, price in DEFAULT_REWARDS:
        db.create_reward(name, description, price)
        created += 1
    return created


def get_catalog(user_id: int = None) -> list[dict]:
    """Каталог с признаком доступности по текущему балансу."""
    balance = db.get_balance(user_id=user_id)
    catalog = []
    for reward in db.list_rewards():
        catalog.append({
            **reward,
            'affordable': balance >= reward['price'],
            'shortage': max(0, reward['price'] - balance),
        })
    return catalog


def buy_reward(reward_id: int, user_id: int = None) -> dict:
    """Покупает награду. Баллы списываются только при успешной покупке."""
    return db.purchase_reward(reward_id, user_id=user_id)


def get_purchases(user_id: int = None) -> list[dict]:
    return db.get_purchased_rewards(user_id=user_id)


def has_reward(reward_id: int, user_id: int = None) -> bool:
    return any(
        purchase['reward_id'] == reward_id
        for purchase in db.get_purchased_rewards(user_id=user_id)
    )
