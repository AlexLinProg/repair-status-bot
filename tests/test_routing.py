"""Апдейты гоняем через настоящий Dispatcher, вместо Telegram подставная сессия.

Тут проверяется то, что не видно в тестах отдельных обработчиков: кто какой роутер ловит.
"""

from datetime import datetime

import pytest
from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from aiogram.methods import GetMe, SendMessage
from aiogram.types import CallbackQuery, Chat, Message, Update, User

from repair_bot import client, demo_handlers, master
from repair_bot.config import Config
from repair_bot.keyboards import StatusCb
from repair_bot.statuses import Status
from repair_bot.storage import Storage

MASTER_ID = 1
USER = 700

# роутеры живут на уровне модулей, подключить их можно только один раз
dp = Dispatcher()
dp.include_routers(master.router, demo_handlers.router, client.router)


class FakeSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.sent: list = []

    async def make_request(self, bot, method, timeout=None):
        self.sent.append(method)
        if isinstance(method, GetMe):
            return User(id=42, is_bot=True, first_name="bot", username="test_bot")
        if isinstance(method, SendMessage):
            return Message(
                message_id=len(self.sent),
                date=datetime.now(),
                chat=Chat(id=method.chat_id, type="private"),
                text=method.text,
            )
        return True

    async def stream_content(self, *args, **kwargs):
        raise NotImplementedError

    async def close(self):
        pass

    def texts(self, chat_id: int) -> list[str]:
        return [m.text for m in self.sent if isinstance(m, SendMessage) and m.chat_id == chat_id]


@pytest.fixture
def db():
    s = Storage(":memory:")
    yield s
    s.close()


@pytest.fixture
def env(db):
    session = FakeSession()
    bot = Bot("42:TEST", session=session)
    cfg = Config(bot_token="", admin_ids={MASTER_ID}, db_path=":memory:", shop_name="Тест")
    return bot, session, cfg


def user(uid: int) -> User:
    return User(id=uid, is_bot=False, first_name="Тест")


def text_update(uid: int, text: str) -> Update:
    msg = Message(
        message_id=1, date=datetime.now(), chat=Chat(id=uid, type="private"), from_user=user(uid), text=text
    )
    return Update(update_id=1, message=msg)


def button_update(uid: int, data: str) -> Update:
    msg = Message(message_id=5, date=datetime.now(), chat=Chat(id=uid, type="private"), text="карточка")
    call = CallbackQuery(id="1", from_user=user(uid), chat_instance="x", data=data, message=msg)
    return Update(update_id=2, callback_query=call)


async def feed(env, db, update):
    bot, _, cfg = env
    await dp.feed_update(bot, update, db=db, cfg=cfg)


async def test_client_cant_use_master_commands(env, db):
    await feed(env, db, text_update(USER, "/new Х-1 | Телефон"))
    assert db.by_number("Х-1") is None


async def test_master_creates_order(env, db):
    await feed(env, db, text_update(MASTER_ID, "/new Х-1 | Телефон | не звонит"))
    order = db.by_number("Х-1")
    assert order is not None
    assert any(order.token in t for t in env[1].texts(MASTER_ID))


async def test_demo_button_from_not_master_goes_to_demo(env, db):
    await feed(env, db, text_update(USER, "/demo"))
    tab = db.demo_orders(USER)[0]
    data = StatusCb(order_id=tab.id, status=Status.READY).pack()
    await feed(env, db, button_update(USER, data))
    assert db.get(tab.id).status == Status.READY
    assert any("Статус заказа обновился" in t for t in env[1].texts(USER))


async def test_not_master_cant_press_real_order_button(env, db):
    order = db.create_order("Х-1", "Телефон")
    data = StatusCb(order_id=order.id, status=Status.ISSUED).pack()
    await feed(env, db, button_update(USER, data))
    assert db.get(order.id).status == Status.ACCEPTED


async def test_client_start_by_link(env, db):
    order = db.create_order("Х-1", "Телефон")
    await feed(env, db, text_update(USER, f"/start {order.token}"))
    assert db.subscribers(order.id) == [USER]
