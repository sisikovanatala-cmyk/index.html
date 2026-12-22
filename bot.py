import asyncio
import logging
import os
import random
import time
import aiohttp
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SPONSORS = []
S = chr(47)
WEBAPP_URL = f"https:{S}{S}sisikovanatala-cmyk.github.io{S}index.html{S}"
REF_GOAL = 3
COOLDOWN = 10
ADMIN_IDS = {7308049934}

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

vip_users = {7308049934}
known_users = {7308049934}
paid_users: set[int] = set()
referrals: dict[int, set[int]] = {}
last_search: dict[int, float] = {}

CONS = list("vklrnzmtpxdfgqw")
VOWS = list("aeiouy")

def make_word(length: int) -> str:
    if length == 5:
        r = random.random()
        if r < 0.25:
            c1, v1, c2 = random.choice(CONS), random.choice(VOWS), random.choice(CONS)
            return f"{c1}{v1}{c1}{v1}{c2}"
        elif r < 0.45:
            c1, v1, c2 = random.choice(CONS), random.choice(VOWS), random.choice(CONS)
            return f"{c1}{v1}{c2}{v1}{c1}"
        return "".join(random.choice(CONS if i % 2 == 0 else VOWS) for i in range(5))
    base = "".join(random.choice(CONS if i % 2 == 0 else VOWS) for i in range(length))
    if random.random() < 0.75:
        pos = random.randint(2, length - 2)
        base = base[:pos] + "_" + base[pos + 1 :]
    return base

async def is_nick_free(session: aiohttp.ClientSession, nick: str) -> bool:
    tg_url = f"https:{S}{S}t.me{S}{nick}"
    frag_url = f"https:{S}{S}fragment.com{S}username{S}{nick}"
    try:
        async with session.get(tg_url, timeout=aiohttp.ClientTimeout(total=4)) as resp:
            if resp.status != 200:
                return False
            html = await resp.text()
            if "tgme_page_title" in html or "tgme_page_extra" in html:
                return False
            if "you can contact" not in html.lower():
                return False
        async with session.get(frag_url, timeout=aiohttp.ClientTimeout(total=4)) as fresp:
            if fresp.status == 200:
                fhtml = (await fresp.text()).lower()
                blocked = ("on auction", "for sale", "sold", "place a bid", "buy now", "tm-section-auction")
                if any(b in fhtml for b in blocked):
                    return False
        return True
    except Exception:
        return False

async def find_free_nicks(length: int, count: int = 4) -> list[str]:
    found = []
    async with aiohttp.ClientSession() as session:
        for _ in range(18):
            candidates = list({make_word(length) for _ in range(10)})
            results = await asyncio.gather(*(is_nick_free(session, c) for c in candidates))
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

def check_cooldown(user_id: int) -> int:
    if user_id in ADMIN_IDS:
        return 0
    now = time.time()
    passed = now - last_search.get(user_id, 0)
    if passed < COOLDOWN:
        return int(COOLDOWN - passed) + 1
    last_search[user_id] = now
    return 0

def main_menu(is_vip: bool = False) -> InlineKeyboardMarkup:
    vip_btn = (
        InlineKeyboardButton(text="💎 VIP: Найти 5-букв (Активно)", callback_data="find_vip")
        if is_vip
        else InlineKeyboardButton(text="💎 Купить VIP (5-букв ники) - 25 ⭐", callback_data="buy_vip")
    )
    app_url = f"{WEBAPP_URL}?vip=1" if is_vip else WEBAPP_URL
    rows = [
        [InlineKeyboardButton(text="🔍 Найти свободный ник (6-7 букв)", callback_data="find_free")],
        [vip_btn],
    ]
    if not is_vip:
        rows.append([InlineKeyboardButton(text=f"👥 Пригласить {REF_GOAL} друзей (VIP бесплатно)", callback_data="ref_info")])
    rows.append([InlineKeyboardButton(text="🌐 Открыть сканер NickRadar", web_app=types.WebAppInfo(url=app_url))])
    return InlineKeyboardMarkup(inline_keyboard=rows)

@dp.message(Command("stats"))
async def cmd_stats(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    total_refs = sum(len(v) for v in referrals.values())
    text = (
        f"📊 **Статистика NickRadar:**\n\n"
        f"👤 Всего запустили бота: **{len(known_users)}**\n"
        f"💎 Всего с VIP: **{len(vip_users)}**\n"
        f"⭐ Купили VIP за Stars: **{len(paid_users)}**\n"
        f"🔗 Пришли по ссылкам друзей: **{total_refs}**"
    )
    await message.answer(text, parse_mode="Markdown")

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    user_id = message.from_user.id
    args = message.text.split(maxsplit=1)
    if user_id not in known_users:
        known_users.add(user_id)
        if len(args) > 1 and args[1].isdigit():
            inviter_id = int(args[1])
            if inviter_id != user_id:
                invited_set = referrals.setdefault(inviter_id, set())
                invited_set.add(user_id)
                count = len(invited_set)
                if count >= REF_GOAL and inviter_id not in vip_users:
                    vip_users.add(inviter_id)
                    try:
                        await bot.send_message(inviter_id, f"🎉 **Поздравляем! {REF_GOAL} друзей запустили бота!**\n\nVIP-доступ к 5-буквенным никам активирован бесплатно!", parse_mode="Markdown", reply_markup=main_menu(True))
                    except Exception:
                        pass
                elif inviter_id not in vip_users:
                    try:
                        await bot.send_message(inviter_id, f"👤 По вашей ссылке запустил бота новый друг! Прогресс: **{count} из {REF_GOAL}**.", parse_mode="Markdown")
                    except Exception:
                        pass
    if not await check_subs(user_id):
        kb = [[InlineKeyboardButton(text=sp["title"], url=sp["url"])] for sp in SPONSORS]
        kb.append([InlineKeyboardButton(text="✅ Я подписался", callback_data="check_sub")])
        await message.answer("📢 Для использования бота подпишитесь на каналы спонсоров:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
        return
    is_vip = user_id in vip_users
    await message.answer("📡 **NickRadar** — поиск свободных юзернеймов в Telegram!\n\nВыберите действие ниже:", parse_mode="Markdown", reply_markup=main_menu(is_vip))

@dp.callback_query(F.data == "ref_info")
async def cb_ref_info(call: types.CallbackQuery):
    user_id = call.from_user.id
    me = await bot.get_me()
    ref_link = f"https:{S}{S}t.me{S}{me.username}?start={user_id}"
    count = len(referrals.get(user_id, set()))
    is_vip = user_id in vip_users
    text = (
        f"👥 **Получи VIP бесплатно за друзей!**\n\n"
        f"Отправь свою ссылку **{REF_GOAL} друзьям** — как только они запустят бота, VIP откроется автоматически.\n\n"
        f"📊 Твой прогресс: **{count} из {REF_GOAL}**\n\n"
        f"🔗 Твоя ссылка (нажми, чтобы скопировать):\n`{ref_link}`"
    )
    await call.message.edit_text(text, parse_mode="Markdown", reply_markup=main_menu(is_vip))

@dp.callback_query(F.data == "check_sub")
async def cb_check_sub(call: types.CallbackQuery):
    if await check_subs(call.from_user.id):
        is_vip = call.from_user.id in vip_users
        await call.message.edit_text("✅ Подписка подтверждена!\n\nВыберите действие:", reply_markup=main_menu(is_vip))
    else:
        await call.answer("❌ Вы подписались не на все каналы!", show_alert=True)

@dp.callback_query(F.data == "find_free")
async def cb_find_free(call: types.CallbackQuery):
    wait = check_cooldown(call.from_user.id)
    if wait > 0:
        await call.answer(f"⏳ Подождите {wait} сек. перед следующим поиском!", show_alert=True)
        return
    await call.message.edit_text("🔎 Сканирую базу Telegram (6-7 символов)...")
    length = random.choice([6, 7])
    nicks = await find_free_nicks(length, count=4)
    is_vip = call.from_user.id in vip_users
    if nicks:
        text = "✨ **Найдены свободные ники:**\n\n" + "\n".join(f"• `@{n}`" for n in nicks) + "\n\nНажмите на ник, чтобы скопировать."
    else:
        text = "😕 Не удалось быстро найти свободные ники. Попробуйте нажать кнопку еще раз!"
    await call.message.edit_text(text, parse_mode="Markdown", reply_markup=main_menu(is_vip))

@dp.callback_query(F.data == "buy_vip")
async def cb_buy_vip(call: types.CallbackQuery):
    await call.message.answer_invoice(title="💎 VIP доступ NickRadar", description="Доступ к поиску коротких 5-буквенных юзернеймов", payload="vip_access", currency="XTR", prices=[LabeledPrice(label="VIP доступ", amount=25)])
    await call.answer()

@dp.pre_checkout_query()
async def pre_checkout_query(query: types.PreCheckoutQuery):
    await query.answer(ok=True)

@dp.message(F.successful_payment)
async def success_payment(message: types.Message):
    vip_users.add(message.from_user.id)
    paid_users.add(message.from_user.id)
    await message.answer("🎉 **Оплата прошла успешно! VIP активирован.**\n\nТеперь вам доступен поиск 5-буквенных ников.", parse_mode="Markdown", reply_markup=main_menu(True))

@dp.callback_query(F.data == "find_vip")
async def cb_find_vip(call: types.CallbackQuery):
    if call.from_user.id not in vip_users:
        await call.answer("❌ У вас нет VIP-доступа!", show_alert=True)
        return
    wait = check_cooldown(call.from_user.id)
    if wait > 0:
        await call.answer(f"⏳ Подождите {wait} сек. перед следующим поиском!", show_alert=True)
        return
    await call.message.edit_text("💎 Сканирую редкие 5-буквенные ники (проверка Fragment)...")
