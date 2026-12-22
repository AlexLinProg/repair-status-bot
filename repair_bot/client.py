from aiogram import Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import Message

from .config import Config
from .keyboards import client_kb
from .storage import Storage
from .texts import client_card

router = Router()

HELLO = (
    "Привет! Здесь можно смотреть, как дела с вашим ремонтом.\n\n"
    "Откройте личную ссылку, которую дали в сервисе, и я буду писать, когда статус поменяется."
)


@router.message(CommandStart(deep_link=True))
async def start_with_token(message: Message, command: CommandObject, db: Storage, cfg: Config):
    order = db.by_token(command.args or "")
    if not order:
        await message.answer("Ссылка не работает( Уточните её, пожалуйста, в сервисе")
        return

    db.subscribe(order.id, message.chat.id)
    await message.answer(client_card(order, cfg.shop_name), reply_markup=client_kb(order))
    await message.answer("Буду писать сюда, как только статус поменяется. Все ваши заказы: /my")


@router.message(CommandStart())
async def start(message: Message, db: Storage):
    await message.answer(HELLO)


@router.message(Command("my"))
async def my_orders(message: Message, db: Storage, cfg: Config):
    orders = db.orders_of(message.chat.id)
    if not orders:
        await message.answer("Пока заказов нет. " + HELLO.split("\n\n")[1])
        return
    for order in orders:
        await message.answer(client_card(order, cfg.shop_name), reply_markup=client_kb(order))
