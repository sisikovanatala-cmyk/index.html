import asyncio
import logging
import os
import random
import string
import aiohttp
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SPONSORS = []
WEBAPP_URL = "https://github.io"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
vip_users = set()

CONS = list("vklrnzmtpxdfg")
VOWS = list("aeiouy")


def make_word(length: int) -> str:
  if length == 5:
    # Для 5 символов добавляем цифру или '_', т.к. 5 чистых букв в Telegram занять нельзя
    chars = string.ascii_lowercase + string.digits + "_"
    while True:
      first = random.choice(string.ascii_lowercase)
      middle = "".join(random.choices(chars, k=3))
      last = random.choice(string.ascii_lowercase + string.digits)
      word = first + middle + last
      if "__" not in word and not word.isalpha():
        return word
  return "".join(
      random.choice(CONS if i % 2 == 0 else VOWS) for i in range(length)
  )


async def is_nick_free(session: aiohttp.ClientSession, nick: str) -> bool:
  headers = {"User-Agent": "Mozilla/5.0"}
  # 1. Проверяем сам Telegram
  try:
    async with session.get(
        f"https://t.me{nick}", headers=headers, timeout=5
    ) as resp:
      text = await resp.text()
      # Если есть кнопка перехода в чат/канал или описание профиля — ник занят
      if (
          "tgme_action_button_new" in text
          or "tgme_page_extra" in text
          or "tgme_page_description" in text
      ):
        return False
  except Exception:
    return False

  # 2. Проверяем аукцион Fragment (чтобы не выдавать платные/аукционные ники)
  try:
    async with session.get(
        f"https://fragment.com{nick}", headers=headers, timeout=5
    ) as frag_resp:
      if frag_resp.status == 200:
        frag_text = await frag_resp.text()
        if (
            "tm-section-header-status" in frag_text
            or "icon-ton" in frag_text
            or "tm-status-avail" in frag_text
            or "tm-status-unavail" in frag_text
        ):
          return False
      elif frag_resp.status != 404:
        return False
  except Exception:
    return False

  return True


async def find_free_nicks(length: int, count: int = 4) -> list[str]:
  found = []
  async with aiohttp.ClientSession() as session:
    for _ in range(45):
      cand = make_word(length)
      if cand not in found and await is_nick_free(session, cand):
        found.append(cand)
        if len(found) >= count:
          break
  return found


async def check_subs(user_id: int) -> bool:
  for sp in SPONSORS:
    try:
      member = await bot.get_chat_member(sp["username"], user_id)
      if member.status in ("left", "kicked"):
        return False
    except Exception:
      continue
  return True
