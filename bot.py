import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import CommandStart
from aiogram.types import Message

from repair_bot import config, master
from repair_bot.storage import Storage


async def start(message: Message):
    await message.answer("Привет! Здесь можно узнать, как дела с вашим ремонтом.")


async def main():
    logging.basicConfig(level=logging.INFO)
    cfg = config.load()
    db = Storage(cfg.db_path)

    bot = Bot(cfg.bot_token, default=DefaultBotProperties(parse_mode="HTML"))
    dp = Dispatcher(db=db, cfg=cfg)
    dp.message.register(start, CommandStart())
    dp.include_router(master.router)

    try:
        await dp.start_polling(bot)
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
