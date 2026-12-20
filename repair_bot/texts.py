from html import escape

from .statuses import label
from .storage import Order

PRICE_STATE = {
    "pending": "(ждём ответа клиента)",
    "approved": "(согласовано)",
    "declined": "(клиент отказался)",
}


def order_card(order: Order) -> str:
    lines = [
        f"<b>Заказ {escape(order.number)}</b>",
        f"Техника: {escape(order.device)}",
    ]
    if order.problem:
        lines.append(f"Неисправность: {escape(order.problem)}")
    lines.append(f"Статус: <b>{label(order.status)}</b>")
    if order.price is not None:
        lines.append(f"Цена: {order.price} руб. {PRICE_STATE.get(order.price_state, '')}".rstrip())
    return "\n".join(lines)
