import sqlite3
from html import escape

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject, CommandStart, Filter
from aiogram.types import CallbackQuery, Message

from .config import Config
from .keyboards import OpenCb, StatusCb, master_kb, orders_kb
from .notify import notify_clients
from .storage import Storage
from .texts import order_card

router = Router()

NEW_HELP = (
    "Формат: <code>/new номер | техника | что случилось</code>\n"
    "Например: <code>/new А-1024 | Ноутбук Lenovo | не включается</code>"
)


class IsMaster(Filter):
    async def __call__(self, event: Message | CallbackQuery, cfg: Config) -> bool:
        return event.from_user is not None and event.from_user.id in cfg.admin_ids


router.message.filter(IsMaster())
router.callback_query.filter(IsMaster())


MASTER_HELP = (
    "Команды мастера:\n"
    "/new номер | техника | что случилось - новый заказ\n"
    "/orders - активные заказы\n"
    "/order номер - карточка заказа и кнопки статуса\n"
    "/price номер сумма что делаем - отправить цену на согласование\n\n"
    "После /new бот даст две ссылки для клиента: страницу статуса и бота. "
    "Любую можно скинуть в смс или мессенджер.\n\n"
    "Потренироваться на выдуманных заказах: /demo"
)


@router.message(Command("help"))
@router.message(CommandStart(), F.text == "/start")
async def master_help(message: Message):
    await message.answer(MASTER_HELP)


async def client_links(bot: Bot, order, cfg: Config) -> str:
    me = await bot.me()
    return (
        "Ссылки для клиента, можно скинуть любую:\n"
        f"страница: {cfg.base_url}/s/{order.token}\n"
        f"телеграм: https://t.me/{me.username}?start={order.token}"
    )


@router.message(Command("new"))
async def new_order(message: Message, command: CommandObject, db: Storage, bot: Bot, cfg: Config):
    parts = [p.strip() for p in (command.args or "").split("|")]
    if len(parts) < 2 or not parts[0] or not parts[1]:
        await message.answer(NEW_HELP)
        return

    number, device = parts[0], parts[1]
    problem = parts[2] if len(parts) > 2 else ""
    # номер дальше идёт в /price через пробел, так что пробелов в нём быть не должно
    if len(number.split()) > 1 or len(number) > 30:
        await message.answer("Номер заказа без пробелов и покороче, например <code>А-1024</code>")
        return
    if len(device) > 100 or len(problem) > 300:
        await message.answer("Слишком длинно, сократи описание техники или неисправности")
        return
    try:
        order = db.create_order(number, device, problem)
    except sqlite3.IntegrityError:
        await message.answer(f"Заказ {escape(number)} уже есть, глянь /order {escape(number)}")
        return
    await send_card(message, order, bot, cfg)


async def send_card(message: Message, order, bot: Bot, cfg: Config):
    await message.answer(
        order_card(order) + "\n\n" + await client_links(bot, order, cfg),
        reply_markup=master_kb(order),
        disable_web_page_preview=True,
    )


@router.message(Command("order"))
async def show_order(message: Message, command: CommandObject, db: Storage, bot: Bot, cfg: Config):
    number = (command.args or "").strip()
    order = db.by_number(number) if number else None
    if not order:
        await message.answer("Не нашёл такой заказ. Пример: <code>/order А-1024</code>")
        return
    await send_card(message, order, bot, cfg)


@router.message(Command("orders"))
async def list_orders(message: Message, db: Storage):
    orders = db.active()
    if not orders:
        await message.answer("Активных заказов нет. Новый: /new")
        return
    await message.answer(f"Активные заказы ({len(orders)}):", reply_markup=orders_kb(orders))


@router.message(Command("price"))
async def ask_price(message: Message, command: CommandObject, db: Storage, bot: Bot, cfg: Config):
    # /price А-1024 4500 замена дисплея
    parts = (command.args or "").split(maxsplit=2)
    if len(parts) < 2 or not parts[1].isdigit() or not 0 < int(parts[1]) < 10_000_000:
        await message.answer(
            "Формат: <code>/price номер сумма что делаем</code>\n"
            "Например: <code>/price А-1024 4500 замена дисплея</code>"
        )
        return

    order = db.by_number(parts[0])
    if not order:
        await message.answer("Не нашёл такой заказ")
        return
    note = parts[2] if len(parts) > 2 else ""
    order = db.request_price(order.id, int(parts[1]), note)
    sent = await notify_clients(bot, db, order, cfg.shop_name)
    if sent:
        await message.answer(f"Отправил цену клиенту, ждём ответ.\n\n{order_card(order)}")
    else:
        await message.answer(
            "Цену записал, но клиент ещё не открывал ссылку в телеге, так что написать ему некуда. "
            "Увидит цену, когда откроет ссылку.\n\n" + order_card(order)
        )


@router.callback_query(OpenCb.filter())
async def open_order(call: CallbackQuery, callback_data: OpenCb, db: Storage, bot: Bot, cfg: Config):
    order = db.get(callback_data.order_id)
    if not order:
        await call.answer("Заказ не найден", show_alert=True)
        return
    await send_card(call.message, order, bot, cfg)
    await call.answer()


@router.callback_query(StatusCb.filter())
async def change_status(
    call: CallbackQuery, callback_data: StatusCb, db: Storage, bot: Bot, cfg: Config
):
    order = db.get(callback_data.order_id)
    if not order:
        await call.answer("Заказ не найден", show_alert=True)
        return
    await apply_status(call, order, callback_data.status, db, bot, cfg)


async def apply_status(call: CallbackQuery, order, status, db: Storage, bot: Bot, cfg: Config):
    # общая часть для мастера и для демо
    if order.status == status:
        await call.answer("Статус и так такой")
        return

    order = db.set_status(order.id, status)
    await call.message.edit_text(
        order_card(order) + "\n\n" + await client_links(bot, order, cfg),
        reply_markup=master_kb(order),
        disable_web_page_preview=True,
    )
    sent = await notify_clients(bot, db, order, cfg.shop_name)
    await call.answer(f"Статус обновлён, уведомил клиентов: {sent}")
