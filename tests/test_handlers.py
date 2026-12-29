from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramForbiddenError
from aiogram.filters import CommandObject

from repair_bot import client, master
from repair_bot.config import Config
from repair_bot.keyboards import PriceCb
from repair_bot.notify import notify_clients
from repair_bot.statuses import Status
from repair_bot.storage import Storage

MASTER_ID = 1
CLIENT_ID = 500


@pytest.fixture
def db():
    s = Storage(":memory:")
    yield s
    s.close()


@pytest.fixture
def cfg():
    return Config(bot_token="", admin_ids={MASTER_ID}, db_path=":memory:", shop_name="Тест")


@pytest.fixture
def bot():
    b = MagicMock()
    b.send_message = AsyncMock()
    b.me = AsyncMock(return_value=SimpleNamespace(username="test_bot"))
    return b


def fake_message(chat_id: int):
    return SimpleNamespace(
        chat=SimpleNamespace(id=chat_id),
        from_user=SimpleNamespace(id=chat_id),
        answer=AsyncMock(),
        edit_text=AsyncMock(),
        edit_reply_markup=AsyncMock(),
    )


def fake_call(chat_id: int):
    return SimpleNamespace(
        message=fake_message(chat_id),
        from_user=SimpleNamespace(id=chat_id),
        answer=AsyncMock(),
    )


def cmd(name: str, args: str | None):
    return CommandObject(prefix="/", command=name, args=args)


def answered(msg) -> str:
    return "\n".join(c.args[0] for c in msg.answer.await_args_list)


async def test_start_by_token_subscribes(db, cfg):
    order = db.create_order("A-1", "Ноутбук")
    msg = fake_message(CLIENT_ID)
    await client.start_with_token(msg, cmd("start", order.token), db, cfg)
    assert db.subscribers(order.id) == [CLIENT_ID]
    assert "A-1" in answered(msg)


async def test_start_with_bad_token(db, cfg):
    db.create_order("A-1", "Ноутбук")
    msg = fake_message(CLIENT_ID)
    await client.start_with_token(msg, cmd("start", "чужое"), db, cfg)
    assert "не работает" in answered(msg)
    assert db.orders_of(CLIENT_ID) == []


async def test_stranger_cant_answer_price(db, cfg, bot):
    order = db.create_order("A-1", "Телефон")
    db.request_price(order.id, 3000)
    call = fake_call(999)
    await client.answer_price(call, PriceCb(order_id=order.id, ok=True), db, bot, cfg)
    assert db.get(order.id).status == Status.APPROVAL
    assert call.answer.await_args.kwargs.get("show_alert")
    bot.send_message.assert_not_awaited()


async def test_price_approved_notifies_master(db, cfg, bot):
    order = db.create_order("A-1", "Телефон")
    db.subscribe(order.id, CLIENT_ID)
    db.request_price(order.id, 3000, "замена гнезда")
    call = fake_call(CLIENT_ID)
    await client.answer_price(call, PriceCb(order_id=order.id, ok=True), db, bot, cfg)
    assert db.get(order.id).status == Status.REPAIR
    chat_id, text = bot.send_message.await_args.args
    assert chat_id == MASTER_ID
    assert "согласовал" in text


async def test_blocked_client_doesnt_break_notify(db, cfg, bot):
    order = db.create_order("A-1", "Телефон")
    db.subscribe(order.id, 10)
    db.subscribe(order.id, 20)

    async def send(chat_id, text, **kwargs):
        if chat_id == 10:
            raise TelegramForbiddenError(method=MagicMock(), message="bot was blocked by the user")

    bot.send_message = AsyncMock(side_effect=send)
    sent = await notify_clients(bot, db, db.get(order.id), cfg.shop_name)
    assert sent == 1


async def test_new_order_from_master(db, bot, cfg):
    msg = fake_message(MASTER_ID)
    await master.new_order(msg, cmd("new", "Б-7 | Планшет | разбит экран"), db, bot, cfg)
    order = db.by_number("Б-7")
    assert order.problem == "разбит экран"
    text = answered(msg)
    assert f"t.me/test_bot?start={order.token}" in text
    assert f"{cfg.base_url}/s/{order.token}" in text


async def test_new_order_twice(db, bot, cfg):
    db.create_order("Б-7", "Планшет")
    msg = fake_message(MASTER_ID)
    await master.new_order(msg, cmd("new", "Б-7 | Планшет"), db, bot, cfg)
    assert "уже есть" in answered(msg)


async def test_price_without_subscriber(db, cfg, bot):
    db.create_order("Б-7", "Планшет")
    msg = fake_message(MASTER_ID)
    await master.ask_price(msg, cmd("price", "Б-7 2500 замена стекла"), db, bot, cfg)
    order = db.by_number("Б-7")
    assert order.price == 2500
    assert order.price_state == "pending"
    assert "не открывал ссылку" in answered(msg)


async def test_price_bad_format(db, cfg, bot):
    db.create_order("Б-7", "Планшет")
    msg = fake_message(MASTER_ID)
    await master.ask_price(msg, cmd("price", "Б-7 дорого"), db, bot, cfg)
    await master.ask_price(msg, cmd("price", "Б-7 0"), db, bot, cfg)
    assert answered(msg).count("Формат") == 2
    assert db.by_number("Б-7").price is None


async def test_number_with_space_rejected(db, bot, cfg):
    msg = fake_message(MASTER_ID)
    await master.new_order(msg, cmd("new", "Б 7 | Планшет"), db, bot, cfg)
    assert "без пробелов" in answered(msg)
    assert db.active() == []


async def test_duplicate_number_is_escaped(db, bot, cfg):
    db.create_order("<b>", "Планшет")
    msg = fake_message(MASTER_ID)
    await master.new_order(msg, cmd("new", "<b> | Планшет"), db, bot, cfg)
    assert "&lt;b&gt;" in answered(msg)
