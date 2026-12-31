import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BotCommand, BotCommandScopeChat

log = logging.getLogger(__name__)

CLIENT = [
    BotCommand(command="my", description="Мои заказы"),
    BotCommand(command="demo", description="Посмотреть на выдуманных заказах"),
]

MASTER = [
    BotCommand(command="orders", description="Активные заказы"),
    BotCommand(command="new", description="Новый заказ"),
    BotCommand(command="order", description="Карточка заказа по номеру"),
    BotCommand(command="price", description="Отправить цену на согласование"),
    BotCommand(command="help", description="Подсказка по командам"),
]


async def setup_commands(bot: Bot, admin_ids: set[int]):
    await bot.set_my_commands(CLIENT)
    for chat_id in admin_ids:
        try:
            await bot.set_my_commands(MASTER, scope=BotCommandScopeChat(chat_id=chat_id))
        except TelegramAPIError as e:
            # мастер ещё ни разу не писал боту, меню появится после перезапуска
            log.warning("не смог поставить меню мастеру %s: %s", chat_id, e)
