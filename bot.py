import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties

from repair_bot import client, config, master
from repair_bot.storage import Storage


async def main():
    logging.basicConfig(level=logging.INFO)
    cfg = config.load()
    db = Storage(cfg.db_path)

    bot = Bot(cfg.bot_token, default=DefaultBotProperties(parse_mode="HTML"))
    dp = Dispatcher(db=db, cfg=cfg)
    dp.include_routers(master.router, client.router)

    try:
        await dp.start_polling(bot)
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
