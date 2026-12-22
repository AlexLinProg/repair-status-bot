import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from .keyboards import client_kb
from .storage import Order, Storage
from .texts import client_card

log = logging.getLogger(__name__)


async def send_safe(bot: Bot, chat_id: int, text: str, **kwargs) -> bool:
    # клиент мог заблокировать бота, из-за этого мастер не должен ловить ошибку
    try:
        await bot.send_message(chat_id, text, **kwargs)
        return True
    except TelegramAPIError as e:
        log.warning("не смог написать %s: %s", chat_id, e)
        return False


async def notify_masters(bot: Bot, admin_ids: set[int], text: str):
    for chat_id in admin_ids:
        await send_safe(bot, chat_id, text)


async def notify_clients(bot: Bot, db: Storage, order: Order, shop: str) -> int:
    sent = 0
    for chat_id in db.subscribers(order.id):
        text = "Статус заказа обновился\n\n" + client_card(order, shop)
        if await send_safe(bot, chat_id, text, reply_markup=client_kb(order)):
            sent += 1
    return sent
