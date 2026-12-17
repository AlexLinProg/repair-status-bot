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
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (number)
);

CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders (id),
    status TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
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
    created_at: str
    updated_at: str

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

    def create_order(self, number: str, device: str, problem: str = "") -> Order:
        token = secrets.token_urlsafe(9)
        ts = now()
        cur = self.db.execute(
            "INSERT INTO orders (number, device, problem, status, token, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (number, device, problem, Status.ACCEPTED.value, token, ts, ts),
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
        row = self.db.execute("SELECT * FROM orders WHERE number = ?", (number,)).fetchone()
        return Order.from_row(row) if row else None

    def by_token(self, token: str) -> Order | None:
        row = self.db.execute("SELECT * FROM orders WHERE token = ?", (token,)).fetchone()
        return Order.from_row(row) if row else None

    def set_status(self, order_id: int, status: Status, note: str = "") -> Order:
        self.db.execute(
            "UPDATE orders SET status = ?, updated_at = ? WHERE id = ?",
            (Status(status).value, now(), order_id),
        )
        self._log(order_id, status, note)
        self.db.commit()
        return self.get(order_id)

    def active(self) -> list[Order]:
        rows = self.db.execute(
            "SELECT * FROM orders WHERE status != ? ORDER BY id DESC", (Status.ISSUED.value,)
        ).fetchall()
        return [Order.from_row(r) for r in rows]
