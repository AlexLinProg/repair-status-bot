from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from .config import Config
from .demo import reset
from .keyboards import client_kb
from .storage import Storage
from .texts import client_card

router = Router()

INTRO = (
    "Это демо, все заказы выдуманные.\n\n"
    "Ниже три заказа так, как их видит клиент. В Д-102 мастер назвал цену, "
    "попробуйте согласиться или отказаться.\n\n"
    "/demo - начать заново"
)


@router.message(Command("demo"))
async def demo(message: Message, db: Storage, cfg: Config):
    orders = reset(db, message.chat.id)
    await message.answer(INTRO)
    for order in orders:
        await message.answer(client_card(order, cfg.shop_name), reply_markup=client_kb(order))
