from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from repair_bot import client, demo_handlers
from repair_bot.config import Config
from repair_bot.demo import fill, reset
from repair_bot.keyboards import PriceCb, StatusCb
from repair_bot.statuses import Status
from repair_bot.storage import Storage

MASTER_ID = 1
USER = 700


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


def fake_call(user_id: int):
    msg = SimpleNamespace(
        chat=SimpleNamespace(id=user_id),
        answer=AsyncMock(),
        edit_text=AsyncMock(),
        edit_reply_markup=AsyncMock(),
    )
    return SimpleNamespace(message=msg, from_user=SimpleNamespace(id=user_id), answer=AsyncMock())


def test_fill_has_three_statuses(db):
    orders = fill(db)
    assert [o.status for o in orders] == [Status.ACCEPTED, Status.APPROVAL, Status.READY]
    assert orders[1].price_state == "pending"


def test_demo_per_user(db):
    reset(db, 1)
    reset(db, 2)
    assert len(db.demo_orders(1)) == 3
    assert len(db.demo_orders(2)) == 3
    # демо не мешает настоящим заказам с тем же номером
    db.create_order("Д-101", "Настоящий заказ")
    assert db.by_number("Д-101").device == "Настоящий заказ"
    assert [o.number for o in db.active()] == ["Д-101"]


def test_demo_again_starts_fresh(db):
    first = reset(db, USER)
    db.answer_price(first[1].id, True)
    second = reset(db, USER)
    assert second[1].price_state == "pending"
    assert len(db.orders_of(USER)) == 3


def test_real_order_cant_be_dropped(db):
    order = db.create_order("A-1", "Телефон")
    with pytest.raises(ValueError):
        db.drop_order(order.id)


async def test_demo_price_goes_to_user_not_master(db, bot, cfg):
    phone = reset(db, USER)[1]
    call = fake_call(USER)
    await client.answer_price(call, PriceCb(order_id=phone.id, ok=True), db, bot, cfg)
    chat_id, text = bot.send_message.await_args.args
    assert chat_id == USER
    assert "согласовал" in text
    assert db.get(phone.id).status == Status.REPAIR


async def test_demo_master_changes_status(db, bot, cfg):
    tab = reset(db, USER)[0]
    call = fake_call(USER)
    await demo_handlers.demo_status(call, StatusCb(order_id=tab.id, status=Status.REPAIR), db, bot, cfg)
    assert db.get(tab.id).status == Status.REPAIR
    # уведомление ушло клиенту, то есть самому человеку
    assert bot.send_message.await_args.args[0] == USER


async def test_stranger_cant_touch_demo(db, bot, cfg):
    tab = reset(db, USER)[0]
    call = fake_call(USER + 1)
    await demo_handlers.demo_status(call, StatusCb(order_id=tab.id, status=Status.READY), db, bot, cfg)
    assert db.get(tab.id).status == Status.ACCEPTED
    assert call.answer.await_args.kwargs.get("show_alert")
