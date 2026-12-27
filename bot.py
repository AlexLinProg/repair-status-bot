import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiohttp import web

from repair_bot import client, config, demo_handlers, master
from repair_bot.storage import Storage
from repair_bot.web import make_app


async def main():
    logging.basicConfig(level=logging.INFO)
    cfg = config.load()
    db = Storage(cfg.db_path)

    bot = Bot(cfg.bot_token, default=DefaultBotProperties(parse_mode="HTML"))
    dp = Dispatcher(db=db, cfg=cfg)
    dp.include_routers(master.router, demo_handlers.router, client.router)

    # страница статуса крутится в том же процессе, база общая
    me = await bot.me()
    runner = web.AppRunner(make_app(db, cfg.shop_name, me.username))
    await runner.setup()
    await web.TCPSite(runner, cfg.web_host, cfg.web_port).start()
    logging.info("страница статуса: %s/s/<токен>", cfg.base_url)

    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
