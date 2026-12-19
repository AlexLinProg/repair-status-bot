import sqlite3

from aiogram import Bot, Router
from aiogram.filters import Command, CommandObject, Filter
from aiogram.types import Message

from .config import Config
from .storage import Storage
from .texts import order_card

router = Router()

NEW_HELP = (
    "Формат: <code>/new номер | техника | что случилось</code>\n"
    "Например: <code>/new А-1024 | Ноутбук Lenovo | не включается</code>"
)


class IsMaster(Filter):
    async def __call__(self, message: Message, cfg: Config) -> bool:
        return message.from_user is not None and message.from_user.id in cfg.admin_ids


router.message.filter(IsMaster())


@router.message(Command("new"))
async def new_order(message: Message, command: CommandObject, db: Storage, bot: Bot):
    parts = [p.strip() for p in (command.args or "").split("|")]
    if len(parts) < 2 or not parts[0] or not parts[1]:
        await message.answer(NEW_HELP)
        return

    number, device = parts[0], parts[1]
    problem = parts[2] if len(parts) > 2 else ""
    try:
        order = db.create_order(number, device, problem)
    except sqlite3.IntegrityError:
        await message.answer(f"Заказ {number} уже есть, глянь /order {number}")
        return

    me = await bot.me()
    link = f"https://t.me/{me.username}?start={order.token}"
    await message.answer(
        order_card(order) + f"\n\nСсылка для клиента:\n{link}",
        disable_web_page_preview=True,
    )
