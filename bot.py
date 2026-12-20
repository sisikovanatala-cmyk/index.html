import asyncio
import logging
import os
import random
import string
from urllib.parse import quote
import aiohttp
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SPONSORS = []
S = chr(47)
WEBAPP_URL = f"https:{S}{S}sisikovanatala-cmyk.github.io{S}index.html{S}"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
vip_users = {7308049934}  # <-- Впишите сюда ваш цифровой ID

CONS = list("vklrnzmtpxdfgqw")
VOWS = list("aeiouy")

def make_word(length: int) -> str:
  if length == 5:
    chars = string.ascii_lowercase + string.digits + "_"
    while True:
      first = random.choice(string.ascii_lowercase)
      middle = "".join(random.choices(chars, k=3))
      last = random.choice(string.ascii_lowercase + string.digits)
      word = first + middle + last
      if "__" not in word and not word.isalpha():
        return word
  base = "".join(
      random.choice(CONS if i % 2 == 0 else VOWS) for i in range(length)
  )
  if random.random() < 0.7:
    pos = random.randint(2, length - 2)
    base = base[:pos] + "_" + base[pos + 1 :]
  return base

async def fetch_via_proxy(session: aiohttp.ClientSession, target_url: str):
  proxy_url = (
      f"https:{S}{S}api.allorigins.win{S}get?url={quote(target_url, safe='')}"
  )
  timeout = aiohttp.ClientTimeout(total=6)
  try:
    async with session.get(proxy_url, timeout=timeout) as resp:
      if resp.status != 200:
        return None
      data = await resp.json()
      return data.get("contents")
  except Exception:
    return None

async def is_nick_free(session: aiohttp.ClientSession, nick: str) -> bool:
  tg_html = await fetch_via_proxy(session, f"https:{S}{S}t.me{S}{nick}")
  if not tg_html:
    return False
  if (
      "tgme_action_button_new" in tg_html
      or "tgme_page_extra" in tg_html
      or "tgme_page_description" in tg_html
  ):
    return False

  frag_html = await fetch_via_proxy(
      session, f"https:{S}{S}fragment.com{S}username{S}{nick}"
  )
  if frag_html and (
      "tm-section-header-status" in frag_html
      or "icon-ton" in frag_html
      or "tm-status-avail" in frag_html
      or "tm-status-unavail" in frag_html
  ):
    return False

  return True

async def find_free_nicks(length: int, count: int = 4) -> list[str]:
  found = []
  async with aiohttp.ClientSession() as session:
    for _ in range(5):
      candidates = list({make_word(length) for _ in range(8)})
      results = await asyncio.gather(
          *(is_nick_free(session, c) for c in candidates)
      )
      for cand, ok in zip(candidates, results):
        if ok and cand not in found:
          found.append(cand)
          if len(found) >= count:
            return found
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

def main_menu(is_vip: bool = False) -> InlineKeyboardMarkup:
  vip_btn = (
      InlineKeyboardButton(
          text="💎 VIP: Найти 5-букв (Активно)", callback_data="find_vip"
      )
      if is_vip
      else InlineKeyboardButton(
          text="💎 Купить VIP (5-букв ники) — 25 ⭐️", callback_data="buy_vip"
      )
  )
  app_url = f"{WEBAPP_URL}?vip=1" if is_vip else WEBAPP_URL
  return InlineKeyboardMarkup(
      inline_keyboard=[
          [
              InlineKeyboardButton(
                  text="🔍 Найти свободный ник (6-7 букв)",
                  callback_data="find_free",
              )
          ],
          [vip_btn],
          [
              InlineKeyboardButton(
                  text="🌐 Открыть сканер NickRadar",
                  web_app=types.WebAppInfo(url=app_url),
              )
          ],
      ]
  )

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
  if not await check_subs(message.from_user.id):
    kb = [
        [InlineKeyboardButton(text=sp["title"], url=sp["url"])]
        for sp in SPONSORS
    ]
    kb.append([
        InlineKeyboardButton(
            text="✅ Я подписался", callback_data="check_sub"
        )
    ])
    await message.answer(
        "👋 Для использования бота подпишитесь на каналы спонсоров:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb),
    )
    return
  is_vip = message.from_user.id in vip_users
  await message.answer(
      "🎯 **NickRadar** — поиск свободных юзернеймов в Telegram!\n\nВыберите"
      " действие ниже:",
      parse_mode="Markdown",
      reply_markup=main_menu(is_vip),
  )

@dp.callback_query(F.data == "check_sub")
async def cb_check_sub(call: types.CallbackQuery):
  if await check_subs(call.from_user.id):
    is_vip = call.from_user.id in vip_users
    await call.message.edit_text(
        "✅ Подписка подтверждена!\n\nВыберите действие:",
        reply_markup=main_menu(is_vip),
    )
  else:
    await call.answer("❌ Вы подписались не на все каналы!", show_alert=True)

@dp.callback_query(F.data == "find_free")
async def cb_find_free(call: types.CallbackQuery):
  await call.message.edit_text(
      "⏳ Сканирую базу Telegram и Fragment (6-7 символов)..."
  )
  length = random.choice([6, 7])
  nicks = await find_free_nicks(length, count=4)
  is_vip = call.from_user.id in vip_users
  if nicks:
    text = (
        "✅ **Найдены свободные ники:**\n\n"
        + "\n".join(f"• `@{n}`" for n in nicks)
        + "\n\nНажмите на ник, чтобы скопировать."
    )
  else:
    text = (
        "😔 Не удалось быстро найти свободные ники. Попробуйте нажать кнопку"
        " еще раз!"
    )
  await call.message.edit_text(
      text, parse_mode="Markdown", reply_markup=main_menu(is_vip)
  )

@dp.callback_query(F.data == "buy_vip")
async def cb_buy_vip(call: types.CallbackQuery):
  await call.message.answer_invoice(
      title="💎 VIP-доступ NickRadar",
      description=(
          "Доступ к поиску коротких 5-символьных юзернеймов с проверкой"
          " Fragment"
      ),
      payload="vip_access",
      currency="XTR",
      prices=[LabeledPrice(label="VIP доступ", amount=25)],
  )
  await call.answer()

@dp.pre_checkout_query()
async def pre_checkout(query: types.PreCheckoutQuery):
  await query.answer(ok=True)

@dp.message(F.successful_payment)
async def success_payment(message: types.Message):
  vip_users.add(message.from_user.id)
  await message.answer(
      "🎉 **Оплата прошла успешно! VIP активирован.**\nТеперь вам доступен"
      " поиск 5-символьных ников.",
      parse_mode="Markdown",
      reply_markup=main_menu(True),
  )

@dp.callback_query(F.data == "find_vip")
async def cb_find_vip(call: types.CallbackQuery):
  if call.from_user.id not in vip_users:
    await call.answer("❌ У вас нет VIP-доступа!", show_alert=True)
    return
  await call.message.edit_text(
      "💎 Сканирую редкие 5-символьные ники (с проверкой Fragment)..."
  )
  nicks = await find_free_nicks(5, count=4)
  if nicks:
    text = (
        "💎 **Свободные 5-символьные ники:**\n\n"
        + "\n".join(f"• `@{n}`" for n in nicks)
        + "\n\nНажмите на ник, чтобы скопировать."
    )
  else:
    text = (
        "😔 Свободные варианты в этой пачке заняты. Нажмите поиск еще раз!"
    )
  await call.message.edit_text(
      text, parse_mode="Markdown", reply_markup=main_menu(True)
  )

async def main():
  await dp.start_polling(bot)

if __name__ == "__main__":
  asyncio.run(main())
