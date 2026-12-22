from aiogram.filters.callback_data import CallbackData
from aiogram.utils.keyboard import InlineKeyboardBuilder

from .statuses import LABELS, Status
from .storage import Order


class StatusCb(CallbackData, prefix="st"):
    order_id: int
    status: Status


class OpenCb(CallbackData, prefix="open"):
    order_id: int


def orders_kb(orders: list[Order]):
    kb = InlineKeyboardBuilder()
    for o in orders:
        kb.button(text=f"{o.number} · {o.device} · {LABELS[o.status]}", callback_data=OpenCb(order_id=o.id))
    kb.adjust(1)
    return kb.as_markup()


class PriceCb(CallbackData, prefix="price"):
    order_id: int
    ok: bool


def client_kb(order: Order):
    if order.price_state != "pending":
        return None
    kb = InlineKeyboardBuilder()
    kb.button(text="Согласен", callback_data=PriceCb(order_id=order.id, ok=True))
    kb.button(text="Не надо ремонт", callback_data=PriceCb(order_id=order.id, ok=False))
    return kb.as_markup()


def master_kb(order: Order):
    kb = InlineKeyboardBuilder()
    for status, text in LABELS.items():
        mark = "• " if status == order.status else ""
        kb.button(text=mark + text, callback_data=StatusCb(order_id=order.id, status=status))
    kb.adjust(2)
    return kb.as_markup()
