"""
backend/bot.py — Telegram bot (aiogram) entry point.
Run with: python -m backend.bot
"""
from __future__ import annotations

import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, types
from aiogram.enums import ParseMode

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
if not TELEGRAM_BOT_TOKEN:
    raise RuntimeError("TELEGRAM_BOT_TOKEN not set")

bot = Bot(token=TELEGRAM_BOT_TOKEN, parse_mode=ParseMode.HTML)
dp = Dispatcher()


@dp.message()
async def handle_message(message: types.Message) -> None:
    if message.text == "/start":
        await message.answer(
            "👋 Welcome to NutriOS!\n\n"
            "Tap the button below to open the Mini App and start tracking calories."
        )
    else:
        await message.answer(
            "Use the Mini App to log meals, scan food, and track your progress! 🥗"
        )


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
