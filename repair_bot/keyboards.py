from aiogram.filters.callback_data import CallbackData
from aiogram.utils.keyboard import InlineKeyboardBuilder

from .statuses import LABELS, Status
from .storage import Order


class StatusCb(CallbackData, prefix="st"):
    order_id: int
    status: Status


def master_kb(order: Order):
    kb = InlineKeyboardBuilder()
    for status, text in LABELS.items():
        mark = "• " if status == order.status else ""
        kb.button(text=mark + text, callback_data=StatusCb(order_id=order.id, status=status))
    kb.adjust(2)
    return kb.as_markup()
