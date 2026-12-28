from aiogram import Bot, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from . import master
from .config import Config
from .demo import reset
from .keyboards import StatusCb, client_kb
from .storage import Storage
from .texts import client_card

router = Router()

INTRO = (
    "Это демо, все заказы выдуманные. Тут вы сразу и клиент, и мастер.\n\n"
    "Ниже три заказа так, как их видит клиент. В Д-102 мастер назвал цену, "
    "попробуйте согласиться или отказаться.\n\n"
    "/demo_master - те же заказы глазами мастера, там можно менять статус и смотреть, что придёт клиенту\n"
    "/demo - начать заново"
)


@router.message(Command("demo"))
async def demo(message: Message, db: Storage, cfg: Config):
    orders = reset(db, message.chat.id)
    await message.answer(INTRO)
    for order in orders:
        await message.answer(client_card(order, cfg.shop_name), reply_markup=client_kb(order))


@router.message(Command("demo_master"))
async def demo_master(message: Message, db: Storage, bot: Bot, cfg: Config):
    orders = db.demo_orders(message.chat.id)
    if not orders:
        await message.answer("Демо-заказов пока нет, начните с /demo")
        return
    await message.answer(
        "Так эти заказы видит мастер. Нажмите другой статус, и клиенту (то есть вам) придёт уведомление."
    )
    for order in orders:
        await master.send_card(message, order, bot, cfg)


# у мастера свой обработчик кнопок статуса, сюда попадают все остальные
@router.callback_query(StatusCb.filter())
async def demo_status(call: CallbackQuery, callback_data: StatusCb, db: Storage, bot: Bot, cfg: Config):
    order = db.get(callback_data.order_id)
    if not order or order.demo_chat != call.from_user.id:
        await call.answer("Статус меняет только мастер", show_alert=True)
        return
    await master.apply_status(call, order, callback_data.status, db, bot, cfg)
