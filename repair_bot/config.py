import os
from dataclasses import dataclass


@dataclass
class Config:
    bot_token: str
    admin_ids: set[int]
    db_path: str
    shop_name: str


def load() -> Config:
    admins = os.getenv("ADMIN_IDS", "")
    return Config(
        bot_token=os.getenv("BOT_TOKEN", ""),
        admin_ids={int(x) for x in admins.replace(" ", "").split(",") if x},
        db_path=os.getenv("DB_PATH", "orders.db"),
        shop_name=os.getenv("SHOP_NAME", "Сервис"),
    )
