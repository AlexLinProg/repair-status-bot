import secrets
import sqlite3
from dataclasses import dataclass
from datetime import datetime

from .statuses import Status

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    number TEXT NOT NULL,
    device TEXT NOT NULL,
    problem TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    token TEXT NOT NULL UNIQUE,
    price INTEGER,
    price_note TEXT NOT NULL DEFAULT '',
    price_state TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    -- демо-заказы принадлежат тому, кто нажал /demo, у настоящих тут NULL
    demo_chat INTEGER
);

-- номер уникален среди настоящих заказов, а демо у каждого свои Д-101..Д-103
CREATE UNIQUE INDEX IF NOT EXISTS orders_number ON orders (number, COALESCE(demo_chat, 0));

CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders (id),
    status TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

-- кто из клиентов подписан на заказ (открыл ссылку в телеге)
CREATE TABLE IF NOT EXISTS subscribers (
    order_id INTEGER NOT NULL REFERENCES orders (id),
    chat_id INTEGER NOT NULL,
    PRIMARY KEY (order_id, chat_id)
);
"""


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


@dataclass
class Order:
    id: int
    number: str
    device: str
    problem: str
    status: Status
    token: str
    price: int | None
    price_note: str
    price_state: str  # '' / pending / approved / declined
    created_at: str
    updated_at: str
    demo_chat: int | None = None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Order":
        data = dict(row)
        data["status"] = Status(data["status"])
        return cls(**data)


class Storage:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def create_order(
        self, number: str, device: str, problem: str = "", demo_chat: int | None = None
    ) -> Order:
        token = secrets.token_urlsafe(9)
        ts = now()
        cur = self.db.execute(
            "INSERT INTO orders (number, device, problem, status, token, created_at, updated_at, demo_chat)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (number, device, problem, Status.ACCEPTED.value, token, ts, ts, demo_chat),
        )
        self._log(cur.lastrowid, Status.ACCEPTED)
        self.db.commit()
        return self.get(cur.lastrowid)

    def _log(self, order_id: int, status: Status, note: str = ""):
        self.db.execute(
            "INSERT INTO history (order_id, status, note, created_at) VALUES (?, ?, ?, ?)",
            (order_id, Status(status).value, note, now()),
        )

    def history(self, order_id: int) -> list[dict]:
        rows = self.db.execute(
            "SELECT status, note, created_at FROM history WHERE order_id = ? ORDER BY id", (order_id,)
        ).fetchall()
        return [dict(r) for r in rows]

    def get(self, order_id: int) -> Order | None:
        row = self.db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return Order.from_row(row) if row else None

    def by_number(self, number: str) -> Order | None:
        row = self.db.execute(
            "SELECT * FROM orders WHERE number = ? AND demo_chat IS NULL", (number,)
        ).fetchone()
        return Order.from_row(row) if row else None

    def by_token(self, token: str) -> Order | None:
        row = self.db.execute("SELECT * FROM orders WHERE token = ?", (token,)).fetchone()
        return Order.from_row(row) if row else None

    def set_status(self, order_id: int, status: Status, note: str = "") -> Order:
        self.db.execute(
            "UPDATE orders SET status = ?, updated_at = ? WHERE id = ?",
            (Status(status).value, now(), order_id),
        )
        if Status(status) != Status.APPROVAL:
            # мастер сам сдвинул статус (например, договорились по телефону), ответа в боте уже не ждём
            self.db.execute(
                "UPDATE orders SET price_state = '' WHERE id = ? AND price_state = 'pending'", (order_id,)
            )
        self._log(order_id, status, note)
        self.db.commit()
        return self.get(order_id)

    def request_price(self, order_id: int, price: int, note: str = "") -> Order:
        """Мастер назвал цену, ждём ответа клиента"""
        self.db.execute(
            "UPDATE orders SET price = ?, price_note = ?, price_state = 'pending' WHERE id = ?",
            (price, note, order_id),
        )
        text = f"Стоимость {price} руб." + (f", {note}" if note else "")
        return self.set_status(order_id, Status.APPROVAL, text)

    def answer_price(self, order_id: int, approved: bool) -> Order | None:
        """Ответ клиента. None, если согласовывать уже нечего (например, нажал кнопку второй раз)"""
        order = self.get(order_id)
        if not order or order.price_state != "pending":
            return None
        state = "approved" if approved else "declined"
        self.db.execute("UPDATE orders SET price_state = ? WHERE id = ?", (state, order_id))
        if approved:
            return self.set_status(order_id, Status.REPAIR, "Клиент согласовал цену")
        # при отказе статус не трогаем, дальше решает мастер
        self._log(order_id, Status.APPROVAL, "Клиент отказался от ремонта")
        self.db.commit()
        return self.get(order_id)

    def subscribe(self, order_id: int, chat_id: int):
        self.db.execute(
            "INSERT OR IGNORE INTO subscribers (order_id, chat_id) VALUES (?, ?)", (order_id, chat_id)
        )
        self.db.commit()

    def subscribers(self, order_id: int) -> list[int]:
        rows = self.db.execute("SELECT chat_id FROM subscribers WHERE order_id = ?", (order_id,))
        return [r["chat_id"] for r in rows]

    def orders_of(self, chat_id: int) -> list[Order]:
        rows = self.db.execute(
            "SELECT o.* FROM orders o JOIN subscribers s ON s.order_id = o.id"
            " WHERE s.chat_id = ? ORDER BY o.id DESC",
            (chat_id,),
        ).fetchall()
        return [Order.from_row(r) for r in rows]

    def active(self) -> list[Order]:
        rows = self.db.execute(
            "SELECT * FROM orders WHERE status != ? AND demo_chat IS NULL ORDER BY id DESC",
            (Status.ISSUED.value,),
        ).fetchall()
        return [Order.from_row(r) for r in rows]

    def demo_orders(self, chat_id: int) -> list[Order]:
        rows = self.db.execute(
            "SELECT * FROM orders WHERE demo_chat = ? ORDER BY number", (chat_id,)
        ).fetchall()
        return [Order.from_row(r) for r in rows]

    def drop_order(self, order_id: int):
        """Только для демо: настоящие заказы не удаляем, у них остаётся история"""
        order = self.get(order_id)
        if not order or order.demo_chat is None:
            raise ValueError("удалять можно только демо-заказы")
        for table in ("history", "subscribers"):
            self.db.execute(f"DELETE FROM {table} WHERE order_id = ?", (order_id,))
        self.db.execute("DELETE FROM orders WHERE id = ?", (order_id,))
        self.db.commit()
