import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiohttp import web

from repair_bot import client, config, demo_handlers, master
from repair_bot.commands import setup_commands
from repair_bot.storage import Storage
from repair_bot.web import make_app


async def main():
    logging.basicConfig(level=logging.INFO)
    cfg = config.load()
    if not cfg.bot_token:
        sys.exit("Нет BOT_TOKEN. Скопируй .env.example в .env и впиши токен от @BotFather")
    if not cfg.admin_ids:
        logging.warning("ADMIN_IDS пустой, командами мастера пользоваться будет некому")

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

    await setup_commands(bot, cfg.admin_ids)
    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
