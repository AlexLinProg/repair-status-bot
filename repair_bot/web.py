from html import escape

from aiohttp import web

from .statuses import HINTS, LABELS, ORDER, Status
from .storage import Storage

DB = web.AppKey("db", Storage)
SHOP = web.AppKey("shop", str)
BOT_NAME = web.AppKey("bot_name", str)

PAGE = """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<meta http-equiv="refresh" content="120">
<title>{title}</title>
<style>
body {{ font-family: -apple-system, "Segoe UI", Roboto, sans-serif; background: #f3f4f6; color: #1f2937;
       margin: 0; padding: 16px; }}
.card {{ max-width: 440px; margin: 24px auto; background: #fff; border-radius: 14px; padding: 20px 22px;
        box-shadow: 0 1px 4px rgba(0, 0, 0, .08); }}
h1 {{ font-size: 20px; margin: 0 0 4px; }}
.muted {{ color: #6b7280; font-size: 14px; }}
.steps {{ list-style: none; padding: 0; margin: 20px 0; }}
.steps li {{ padding: 8px 0 8px 30px; position: relative; color: #9ca3af; }}
.steps li::before {{ content: ""; position: absolute; left: 4px; top: 12px; width: 12px; height: 12px;
                    border-radius: 50%; border: 2px solid #d1d5db; box-sizing: border-box; }}
.steps li.done {{ color: #1f2937; }}
.steps li.done::before {{ background: #10b981; border-color: #10b981; }}
.steps li.now {{ color: #111827; font-weight: 600; }}
.steps li.now::before {{ background: #fff; border: 4px solid #2563eb; }}
.hint {{ background: #eff6ff; border-radius: 10px; padding: 12px 14px; }}
.price {{ background: #fffbeb; border-radius: 10px; padding: 12px 14px; margin-top: 12px; }}
.btn {{ display: block; text-align: center; background: #2563eb; color: #fff; text-decoration: none;
       border-radius: 10px; padding: 12px; margin-top: 16px; font-weight: 600; }}
.history {{ margin-top: 20px; font-size: 14px; }}
.history div {{ padding: 4px 0; border-top: 1px solid #f3f4f6; }}
.history span {{ color: #6b7280; display: inline-block; min-width: 92px; }}
</style>
</head>
<body>
<div class="card">
{body}
</div>
</body>
</html>
"""


def steps(current: Status) -> str:
    idx = ORDER.index(current)
    items = []
    for i, status in enumerate(ORDER):
        cls = "done" if i < idx else "now" if i == idx else ""
        items.append(f'<li class="{cls}">{LABELS[status]}</li>')
    return '<ul class="steps">' + "".join(items) + "</ul>"


def short_date(iso: str) -> str:
    # 2026-03-14T15:20:11 -> 14.03 15:20
    date, _, time = iso.partition("T")
    return f"{date[8:10]}.{date[5:7]} {time[:5]}"


def history_block(rows: list[dict]) -> str:
    lines = []
    for row in reversed(rows):
        text = row["note"] or LABELS[Status(row["status"])]
        lines.append(f"<div><span>{short_date(row['created_at'])}</span>{escape(text)}</div>")
    return '<div class="history"><b>История</b>' + "".join(lines) + "</div>"


def render(title: str, body: str) -> str:
    return PAGE.format(title=escape(title), body=body)


async def status_page(request: web.Request) -> web.Response:
    db = request.app[DB]
    shop = request.app[SHOP]
    order = db.by_token(request.match_info["token"])
    if not order:
        body = (
            "<h1>Заказ не найден</h1>"
            '<p class="muted">Проверьте ссылку или уточните её в сервисе.</p>'
        )
        return web.Response(text=render("Заказ не найден", body), content_type="text/html", status=404)

    body = (
        f'<div class="muted">{escape(shop)}</div>'
        f"<h1>Заказ {escape(order.number)}</h1>"
        f'<div class="muted">{escape(order.device)}</div>'
        + steps(order.status)
        + f'<div class="hint">{HINTS[order.status]}</div>'
    )
    if order.price_state == "pending":
        what = f" ({escape(order.price_note)})" if order.price_note else ""
        body += (
            f'<div class="price">Стоимость ремонта: <b>{order.price} руб.</b>{what}<br>'
            "Ответить можно в Telegram или по телефону сервиса.</div>"
        )
    bot_name = request.app[BOT_NAME]
    if bot_name:
        link = f"https://t.me/{bot_name}?start={order.token}"
        label = "Ответить в Telegram" if order.price_state == "pending" else "Получать уведомления в Telegram"
        body += f'<a class="btn" href="{escape(link)}">{label}</a>'
    body += history_block(db.history(order.id))
    return web.Response(text=render(f"Заказ {order.number}", body), content_type="text/html")


@web.middleware
async def private_headers(request: web.Request, handler):
    # страница личная: не кэшировать и не светить токен в referer
    resp = await handler(request)
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["X-Robots-Tag"] = "noindex"
    return resp


def make_app(db: Storage, shop: str, bot_name: str = "") -> web.Application:
    app = web.Application(middlewares=[private_headers])
    app[DB] = db
    app[SHOP] = shop
    app[BOT_NAME] = bot_name
    app.router.add_get("/s/{token}", status_page)
    return app
