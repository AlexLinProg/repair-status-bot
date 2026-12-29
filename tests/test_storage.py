import pytest

from repair_bot.statuses import Status
from repair_bot.storage import Storage


@pytest.fixture
def db():
    s = Storage(":memory:")
    yield s
    s.close()


def test_new_order_is_accepted(db):
    order = db.create_order("A-101", "Ноутбук", "не включается")
    assert order.status == Status.ACCEPTED
    assert len(order.token) >= 12
    assert db.by_token(order.token).number == "A-101"


def test_tokens_are_different(db):
    a = db.create_order("A-1", "Телефон")
    b = db.create_order("A-2", "Телефон")
    assert a.token != b.token


def test_status_goes_to_history(db):
    order = db.create_order("A-1", "Телефон")
    db.set_status(order.id, Status.READY, "заменили разъём")
    hist = db.history(order.id)
    assert [h["status"] for h in hist] == ["accepted", "ready"]
    assert hist[-1]["note"] == "заменили разъём"


def test_issued_not_in_active(db):
    a = db.create_order("A-1", "Телефон")
    db.create_order("A-2", "Планшет")
    db.set_status(a.id, Status.ISSUED)
    assert [o.number for o in db.active()] == ["A-2"]


def test_price_approved(db):
    order = db.create_order("A-1", "Телефон")
    order = db.request_price(order.id, 4500, "замена дисплея")
    assert order.status == Status.APPROVAL
    assert order.price_state == "pending"
    order = db.answer_price(order.id, True)
    assert order.status == Status.REPAIR
    assert order.price_state == "approved"


def test_price_declined_keeps_status(db):
    order = db.create_order("A-1", "Телефон")
    db.request_price(order.id, 4500)
    order = db.answer_price(order.id, False)
    assert order.status == Status.APPROVAL
    assert order.price_state == "declined"


def test_second_answer_ignored(db):
    order = db.create_order("A-1", "Телефон")
    db.request_price(order.id, 1000)
    assert db.answer_price(order.id, True) is not None
    assert db.answer_price(order.id, False) is None


def test_master_moves_status_while_price_pending(db):
    # договорились по телефону, мастер сам поставил "в ремонте"
    order = db.create_order("A-1", "Телефон")
    db.request_price(order.id, 1000)
    order = db.set_status(order.id, Status.REPAIR)
    assert order.price_state == ""
    assert order.price == 1000
    # старая кнопка у клиента уже ничего не меняет
    assert db.answer_price(order.id, False) is None
    assert db.get(order.id).status == Status.REPAIR


def test_subscribe_twice(db):
    order = db.create_order("A-1", "Телефон")
    db.subscribe(order.id, 42)
    db.subscribe(order.id, 42)
    assert db.subscribers(order.id) == [42]
    assert [o.number for o in db.orders_of(42)] == ["A-1"]
