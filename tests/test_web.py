import pytest
from aiohttp.test_utils import TestClient, TestServer

from repair_bot.statuses import Status
from repair_bot.storage import Storage
from repair_bot.web import make_app


@pytest.fixture
def db():
    s = Storage(":memory:")
    yield s
    s.close()


@pytest.fixture
async def http(db):
    async with TestClient(TestServer(make_app(db, "Мастерская", "test_bot"))) as c:
        yield c


async def test_page_shows_status(db, http):
    order = db.create_order("A-1", "Ноутбук")
    db.set_status(order.id, Status.READY)
    resp = await http.get(f"/s/{order.token}")
    text = await resp.text()
    assert resp.status == 200
    assert "Заказ A-1" in text
    assert '<li class="now">Готово</li>' in text
    assert f"t.me/test_bot?start={order.token}" in text


async def test_unknown_token(db, http):
    db.create_order("A-1", "Ноутбук")
    resp = await http.get("/s/nope")
    assert resp.status == 404
    assert "A-1" not in await resp.text()


async def test_page_escapes_html(db, http):
    order = db.create_order("A-1", "<script>alert(1)</script>")
    text = await (await http.get(f"/s/{order.token}")).text()
    assert "<script>" not in text
    assert "&lt;script&gt;" in text


async def test_pending_price_on_page(db, http):
    order = db.create_order("A-1", "Телефон")
    db.request_price(order.id, 3500, "замена аккумулятора")
    text = await (await http.get(f"/s/{order.token}")).text()
    assert "3500 руб." in text
    assert "Ответить в Telegram" in text


async def test_page_not_cached(db, http):
    order = db.create_order("A-1", "Телефон")
    resp = await http.get(f"/s/{order.token}")
    assert resp.headers["Cache-Control"] == "no-store"
    assert resp.headers["Referrer-Policy"] == "no-referrer"
