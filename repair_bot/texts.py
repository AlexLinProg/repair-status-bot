from html import escape

from .statuses import HINTS, LABELS, ORDER, Status, label
from .storage import Order

PRICE_STATE = {
    "pending": "(ждём ответа клиента)",
    "approved": "(согласовано)",
    "declined": "(клиент отказался)",
}


def progress(order: Order) -> str:
    current = ORDER.index(order.status)
    lines = []
    for i, status in enumerate(ORDER):
        if i < current:
            lines.append(f"✓ {LABELS[status]}")
        elif i == current:
            lines.append(f"<b>● {LABELS[status]}</b>")
        else:
            lines.append(f"○ {LABELS[status]}")
    return "\n".join(lines)


def client_card(order: Order, shop: str) -> str:
    lines = [
        f"<b>{escape(shop)}, заказ {escape(order.number)}</b>",
        escape(order.device),
        "",
        progress(order),
        "",
        HINTS[order.status],
    ]
    if order.status == Status.APPROVAL and order.price_state == "declined":
        lines[-1] = "Вы отказались от ремонта. Мастер свяжется с вами и скажет, когда можно забрать технику."
    if order.price is not None and order.price_state == "pending":
        what = f" ({escape(order.price_note)})" if order.price_note else ""
        lines.append(f"\nСтоимость ремонта: <b>{order.price} руб.</b>{what}")
        lines.append("Согласны?")
    return "\n".join(lines)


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
