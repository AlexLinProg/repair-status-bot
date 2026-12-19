from html import escape

from .statuses import label
from .storage import Order


def order_card(order: Order) -> str:
    lines = [
        f"<b>Заказ {escape(order.number)}</b>",
        f"Техника: {escape(order.device)}",
    ]
    if order.problem:
        lines.append(f"Неисправность: {escape(order.problem)}")
    lines.append(f"Статус: <b>{label(order.status)}</b>")
    return "\n".join(lines)
