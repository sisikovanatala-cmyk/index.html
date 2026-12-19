import asyncio
import logging
import os
import random
import aiohttp
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    PreCheckoutQuery,
    WebAppInfo,
)

BOT_TOKEN = os.getenv("BOT_TOKEN", "")

# Каналы-спонсоры (бот должен быть админом в канале для проверки подписки)
SPONSORS = [
    # {"name": "Спонсор 1", "username": "@ваш_канал", "url": "https://" + "t.me/ваш_канал"},
]

WEBAPP_URL = "https://" + "sisikovanatala-cmyk.github.io/index.html/"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

vip_users = set()

CONS = list("vklrnzmtsxdfg")
VOWS = list("aeiouy")

def make_word(length: int) -> str:
    return "".join(
        random.choice(CONS if i % 2 == 0 else VOWS) for i in range(length)
    )

async def is_nick_free(session: aiohttp.ClientSession, nick: str) -> bool:
    url = "https://" + f"t.me/{nick}"
    try:
        async with session.get(url, timeout=5) as resp:
            text = await resp.text()
            return "tgme_page_title" not in text
    except Exception:
        return False

async def find_free_nicks(length: int, count: int = 4) -> list[str]:
    found = []
    async with aiohttp.ClientSession() as session:
        for _ in range(30):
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

def main_menu(user_id: int) -> InlineKeyboardMarkup:
    is_vip = user_id in vip_users
    url = f"{WEBAPP_URL}?vip={'1' if is_vip else '0'}"
    buttons = [
        [InlineKeyboardButton(text="📡 Открыть сканер NickRadar", web_app=WebAppInfo(url=url))],
        [InlineKeyboardButton(text="🔍 Быстрый поиск в чате (6–7 букв)", callback_data="scan_free")],
    ]
    if is_vip:
        buttons.append([InlineKeyboardButton(text="👑 VIP-поиск в чате (5 букв)", callback_data="scan_vip")])
    else:
        buttons.append([InlineKeyboardButton(text="👑 Купить VIP-доступ (5 букв) • 15 ⭐", callback_data="buy_vip")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    if SPONSORS and not await check_subs(message.from_user.id):
        kb = [[InlineKeyboardButton(text=f"➕ {s['name']}", url=s["url"])] for s in SPONSORS]
        kb.append([InlineKeyboardButton(text="✅ Проверить подписку", callback_data="check_sub")])
        await message.answer(
            "👋 Добро пожаловать в **NickRadar**!\n\n"
            "Чтобы запустить бесплатный поиск красивых юзернеймов, подпишитесь на наших спонсоров:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=kb),
            parse_mode="Markdown",
        )
        return

    await message.answer(
        "📡 **NickRadar готов к работе!**\n\n"
        "• Обычный поиск (6–7 букв) — **Бесплатно**\n"
        "• VIP-поиск редких ников (5 букв) — **15 ⭐**\n\n"
        "Нажмите кнопку ниже, чтобы начать:",
        reply_markup=main_menu(message.from_user.id),
        parse_mode="Markdown",
    )

@dp.message(Command("terms"))
async def cmd_terms(message: types.Message):
    await message.answer(
        "📜 **Условия использования NickRadar**\n\n"
        "Бот предоставляет цифровой сервис по генерации и проверке доступности свободных юзернеймов в Telegram. "
        "Оплата VIP-доступа за Telegram Stars открывает функцию поиска 5-буквенных комбинаций и возврату после активации не подлежит.",
        parse_mode="Markdown",
    )

@dp.message(Command("paysupport"))
async def cmd_paysupport(message: types.Message):
    await message.answer(
        "🛠 **Поддержка по платежам**\n\n"
        "Если у вас списались Telegram Stars, но VIP-доступ не активировался, напишите нам в ответ на это сообщение с указанием вашего ID.",
        parse_mode="Markdown",
    )

@dp.callback_query(F.data == "check_sub")
async def cb_check_sub(call: types.CallbackQuery):
    if await check_subs(call.from_user.id):
        await call.message.edit_text(
            "✅ Подписка подтверждена! Выберите режим поиска:",
            reply_markup=main_menu(call.from_user.id),
        )
    else:
        await call.answer("❌ Вы подписались не на все каналы!", show_alert=True)

@dp.callback_query(F.data == "scan_free")
async def cb_scan_free(call: types.CallbackQuery):
    await call.answer("Сканирую базу Telegram...")
    msg = await call.message.answer("📡 Ищу свободные ники из 6–7 букв...")
    nicks = await find_free_nicks(random.choice([6, 7]), count=4)
    if nicks:
        res = "\n".join([f"🟢 `@{n}`" for n in nicks])
        await msg.edit_text(f"**Найдены свободные юзернеймы:**\n\n{res}\n\n_(Нажмите на ник, чтобы скопировать)_", parse_mode="Markdown")
    else:
        await msg.edit_text("Попробуйте ещё раз через пару секунд.")

@dp.callback_query(F.data == "buy_vip")
async def cb_buy_vip(call: types.CallbackQuery):
    await call.answer()
    await bot.send_invoice(
        chat_id=call.from_user.id,
        title="VIP-доступ NickRadar",
        description="Доступ к поиску редких свободных юзернеймов из 5 букв в Telegram.",
        payload="vip_5_letters",
        currency="XTR",
        prices=[LabeledPrice(label="VIP-поиск (5 букв)", amount=15)],
    )

@dp.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery):
    await query.answer(ok=True)

@dp.message(F.successful_payment)
async def on_paid(message: types.Message):
    vip_users.add(message.from_user.id)
    await message.answer(
        "🎉 **Оплата 15 ⭐ прошла успешно!**\n\nVIP-поиск свободных ников из 5 букв активирован.",
        reply_markup=main_menu(message.from_user.id),
        parse_mode="Markdown",
    )

@dp.callback_query(F.data == "scan_vip")
async def cb_scan_vip(call: types.CallbackQuery):
    if call.from_user.id not in vip_users:
        await call.answer("Сначала активируйте VIP за 15 ⭐!", show_alert=True)
        return
    await call.answer("Ищу редкие 5-буквенные ники...")
    msg = await call.message.answer("👑 Сканирую редкие 5-буквенные юзернеймы...")
    nicks = await find_free_nicks(5, count=4)
    if nicks:
        res = "\n".join([f"👑 `@{n}`" for n in nicks])
        await msg.edit_text(f"**Редкие свободные VIP-ники (5 букв):**\n\n{res}", parse_mode="Markdown")
    else:
        await msg.edit_text("Редкие ники сейчас заняты, нажмите поиск ещё раз!")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
    
