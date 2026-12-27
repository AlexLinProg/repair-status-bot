"""Три выдуманных заказа, чтобы показать бота и страницу без настоящей мастерской.

python -m repair_bot.demo  - зальёт их в базу из DB_PATH и напечатает ссылки на страницы
"""

from . import config
from .statuses import Status
from .storage import Order, Storage


def fill(db: Storage, chat_id: int | None = None) -> list[Order]:
    """chat_id - для /demo в боте: заказы видит и меняет только этот человек"""
    # просто принят, мастер ещё не смотрел
    tab = db.create_order(
        "Д-101", "Планшет Samsung Galaxy Tab A8", "не включается после падения", chat_id
    )

    # мастер нашёл причину и ждёт, согласится ли клиент на цену
    phone = db.create_order("Д-102", "Смартфон iPhone 12", "разбит экран, сенсор работает", chat_id)
    db.request_price(phone.id, 7900, "замена дисплея")

    # прошёл весь путь до "готово"
    laptop = db.create_order("Д-103", "Ноутбук Acer Aspire 5", "не заряжается", chat_id)
    db.request_price(laptop.id, 2800, "замена разъёма питания")
    db.answer_price(laptop.id, True)
    db.set_status(laptop.id, Status.READY, "Заменили разъём, ноутбук заряжается")

    return [db.get(o.id) for o in (tab, phone, laptop)]


def reset(db: Storage, chat_id: int) -> list[Order]:
    """/demo заново: старые демо-заказы этого человека убираем и заводим свежие"""
    for order in db.demo_orders(chat_id):
        db.drop_order(order.id)
    orders = fill(db, chat_id)
    for order in orders:
        db.subscribe(order.id, chat_id)
    return orders


def main():
    cfg = config.load()
    db = Storage(cfg.db_path)
    try:
        if db.by_number("Д-101"):
            orders = [db.by_number(n) for n in ("Д-101", "Д-102", "Д-103")]
            print("Демо-заказы уже есть в", cfg.db_path)
        else:
            orders = fill(db)
            print("Залил демо-заказы в", cfg.db_path)
        for o in orders:
            print(f"  {o.number}  {o.device}: {cfg.base_url}/s/{o.token}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
