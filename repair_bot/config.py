import os
from dataclasses import dataclass


@dataclass
class Config:
    bot_token: str
    admin_ids: set[int]
    db_path: str
    shop_name: str
    web_host: str = "127.0.0.1"
    web_port: int = 8080
    base_url: str = "http://localhost:8080"


def read_env_file(path: str = ".env"):
    """Простенький разбор .env, чтобы не тянуть лишнюю зависимость. Переменные окружения важнее файла"""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def load() -> Config:
    read_env_file()
    admins = os.getenv("ADMIN_IDS", "")
    port = int(os.getenv("WEB_PORT", "8080"))
    return Config(
        bot_token=os.getenv("BOT_TOKEN", ""),
        admin_ids={int(x) for x in admins.replace(" ", "").split(",") if x},
        db_path=os.getenv("DB_PATH", "orders.db"),
        shop_name=os.getenv("SHOP_NAME", "Сервис"),
        web_host=os.getenv("WEB_HOST", "127.0.0.1"),
        web_port=port,
        # адрес, по которому клиент откроет страницу. если стоит за nginx, тут домен сервиса
        base_url=os.getenv("BASE_URL", f"http://localhost:{port}").rstrip("/"),
    )
