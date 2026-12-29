from html import escape

from aiogram import Bot, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import CallbackQuery, Message

from .config import Config
from .keyboards import PriceCb, client_kb
from .notify import notify_masters, send_safe
from .storage import Storage
from .texts import client_card

router = Router()

HELLO = (
    "Привет! Здесь можно смотреть, как дела с вашим ремонтом.\n\n"
    "Откройте личную ссылку, которую дали в сервисе, и я буду писать, когда статус поменяется.\n\n"
    "Посмотреть, как это работает, на выдуманных заказах: /demo"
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


@router.callback_query(PriceCb.filter())
async def answer_price(call: CallbackQuery, callback_data: PriceCb, db: Storage, bot: Bot, cfg: Config):
    # отвечать может только тот, кто открыл заказ по ссылке
    if call.message.chat.id not in db.subscribers(callback_data.order_id):
        await call.answer("Это не ваш заказ", show_alert=True)
        return

    order = db.answer_price(callback_data.order_id, callback_data.ok)
    if not order:
        await call.answer("Ответ уже не нужен, спасибо!")
        await call.message.edit_reply_markup(reply_markup=None)
        return

    await call.message.edit_text(client_card(order, cfg.shop_name), reply_markup=None)
    if callback_data.ok:
        await call.answer("Отлично, мастер приступает")
        verdict = "согласовал цену, можно чинить"
    else:
        await call.answer("Хорошо, мастер свяжется с вами")
        verdict = "отказался от ремонта"
    text = (
        f"Заказ {escape(order.number)} ({escape(order.device)}): клиент {verdict}.\n"
        f"Цена была {order.price} руб."
    )
    if order.demo_chat:
        # в демо настоящему мастеру не пишем, показываем самому человеку
        await send_safe(
            bot,
            order.demo_chat,
            f"Так мастеру придёт ваш ответ:\n\n{text}\nЗаказы глазами мастера: /demo_master",
        )
        return
    await notify_masters(bot, cfg.admin_ids, text + f" Карточка: /order {escape(order.number)}")
