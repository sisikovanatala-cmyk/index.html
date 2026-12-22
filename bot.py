import asyncio, logging, os, random, time, aiohttp
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton as Btn, InlineKeyboardMarkup as Kb, LabeledPrice

BOT_TOKEN, SPONSORS = os.getenv("BOT_TOKEN", ""), []
S, BT, DM = chr(47), chr(96), chr(128142)
WEBAPP_URL = f"https:{S}{S}sisikovanatala-cmyk.github.io{S}index.html{S}"
REF_GOAL, COOLDOWN, ADMIN_IDS = 3, 10, {7308049934}
logging.basicConfig(level=logging.INFO)
bot, dp = Bot(token=BOT_TOKEN), Dispatcher()
vip_users, known_users, paid_users, referrals, last_search = {7308049934}, {7308049934}, set(), {}, {}
CONS, VOWS, HARD = list("bcdfghjklmnpqrstvwxz"), list("aeiouy"), set("qwxzy")

def make_word(n: int) -> str:
    if n == 5:
        while True:
            w = f"{random.choice(CONS)}{random.choice(VOWS)}{random.choice(CONS)}{random.choice(VOWS)}{random.choice(CONS)}" if random.random() < 0.25 else "".join(random.choice(CONS if i % 2 == 0 else VOWS) for i in range(5))
            if sum(1 for c in w if c in HARD) <= 2: return w
    b = "".join(random.choice(CONS if i % 2 == 0 else VOWS) for i in range(n))
    return b[:(p := random.randint(2, n - 2))] + "_" + b[p + 1:] if random.random() < 0.75 else b

async def chk_tg(s: aiohttp.ClientSession, nick: str) -> bool:
    try:
        async with s.get(f"https:{S}{S}t.me{S}{nick}", timeout=aiohttp.ClientTimeout(total=5)) as r:
            h = (await r.text()).lower()
            return r.status == 200 and all(x not in h for x in ("tgme_page_title", "tgme_page_extra", "you can contact"))
    except Exception: return False

async def chk_strict(s: aiohttp.ClientSession, nick: str) -> bool:
    try:
        await bot.get_chat(f"@{nick}")
        return False
    except Exception as e:
        err = str(e).lower()
        if "chat not found" not in err and "username not occupied" not in err: return False
    try:
        async with s.get(f"https:{S}{S}fragment.com{S}username{S}{nick}", timeout=aiohttp.ClientTimeout(total=6)) as r:
            if r.status == 200:
                h = (await r.text()).lower()
                if any(m in h for m in ("on auction", "available", "sold", "tm-status-avail", "tm-status-sold", "place a bid", "buy now", "minimum bid", "highest bid", "for sale")): return False
    except Exception: pass
    return True

async def find_nicks(length: int, strict: bool = False) -> list[str]:
    found = []
    async with aiohttp.ClientSession(headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}) as s:
        for _ in range(25 if strict else 10):
            cands = list({make_word(length) for _ in range(15)})
            tg_ok = [c for c, ok in zip(cands, await asyncio.gather(*(chk_tg(s, c) for c in cands))) if ok and c not in found]
            if not tg_ok: continue
            if not strict:
                for c in tg_ok:
                    found.append(c)
                    if len(found) >= 4: return found
            else:
                for c in tg_ok:
                    if await chk_strict(s, c) and c not in found:
                        found.append(c)
                        if len(found) >= 4: return found
    return found

def check_cd(uid: int) -> int:
    if uid in ADMIN_IDS: return 0
    if (p := time.time() - last_search.get(uid, 0)) < COOLDOWN: return int(COOLDOWN - p) + 1
    last_search[uid] = time.time()
    return 0

def menu(vip: bool = False) -> Kb:
    rows = [[Btn(text="🔍 Найти ник (6-7 букв)", callback_data="find_free")]] + ([[Btn(text="⚡ Обычная проверка 5-букв", callback_data="find_vip")], [Btn(text="🛡 Сильная проверка 5-букв", callback_data="find_vip_strict")]] if vip else [[Btn(text=f"{DM} Купить VIP (5-букв)", callback_data="buy_vip")], [Btn(text=f"🎁 Пригласить {REF_GOAL} друзей", callback_data="ref_info")]]) + [[Btn(text="🌐 Открыть сканер NickRadar", web_app=types.WebAppInfo(url=f"{WEBAPP_URL}?vip={int(vip)}"))]]
    return Kb(inline_keyboard=rows)

@dp.message(Command("stats"))
async def cmd_stats(m: types.Message):
    if m.from_user.id in ADMIN_IDS: await m.answer(f"📊 Всего: **{len(known_users)}** | {DM} VIP: **{len(vip_users)}** | ⭐ Оплат: **{len(paid_users)}**", parse_mode="Markdown")

@dp.message(CommandStart())
async def cmd_start(m: types.Message):
    uid, args = m.from_user.id, m.text.split(maxsplit=1)
    if uid not in known_users:
        known_users.add(uid)
        if len(args) > 1 and args[1].isdigit() and int(args[1]) != uid:
            s = referrals.setdefault(inv := int(args[1]), set()); s.add(uid)
            if len(s) >= REF_GOAL and inv not in vip_users: vip_users.add(inv)
    await m.answer("📡 **NickRadar** — поиск свободных юзернеймов!\n\nВыберите действие:", parse_mode="Markdown", reply_markup=menu(uid in vip_users))

@dp.callback_query(F.data.in_({"ref_info", "back_main", "buy_vip"}))
async def cb_nav(c: types.CallbackQuery):
    if c.data == "buy_vip":
        await c.message.answer_invoice(title=f"{DM} VIP NickRadar", description="Поиск 5-буквенных ников", payload="vip", currency="XTR", prices=[LabeledPrice(label="VIP", amount=50)]); return await c.answer()
    txt = f"🎁 **VIP за друзей!**\nСсылка:\n{BT}https:{S}{S}t.me{S}{(await bot.get_me()).username}?start={c.from_user.id}{BT}\nПриглашено: **{len(referrals.get(c.from_user.id, set()))}/{REF_GOAL}**" if c.data == "ref_info" else "📡 **NickRadar** — поиск свободных юзернеймов!\n\nВыберите действие:"
    await c.message.edit_text(txt, parse_mode="Markdown", reply_markup=Kb(inline_keyboard=[[Btn(text="🔙 Назад", callback_data="back_main")]]) if c.data == "ref_info" else menu(c.from_user.id in vip_users))

@dp.pre_checkout_query()
async def pre_q(q: types.PreCheckoutQuery): await q.answer(ok=True)

@dp.message(F.successful_payment)
async def ok_pay(m: types.Message):
    vip_users.add(m.from_user.id); paid_users.add(m.from_user.id)
    await m.answer(f"🎉 **{DM} VIP активирован!**", parse_mode="Markdown", reply_markup=menu(True))

@dp.callback_query(F.data.in_({"find_free", "find_vip", "find_vip_strict"}))
async def cb_search(c: types.CallbackQuery):
    if c.data != "find_free" and c.from_user.id not in vip_users: return await c.answer("❌ Нет VIP!", show_alert=True)
    if (w := check_cd(c.from_user.id)) > 0: return await c.answer(f"⏳ Подождите {w} сек.!", show_alert=True)
    strict, is_free = c.data == "find_vip_strict", c.data == "find_free"
    await c.message.edit_text("🛡 Идёт сильная проверка 5-букв (без аукционов)..." if strict else ("🔍 Сканирую базу (6-7 букв)..." if is_free else "⚡ Ищу 5-буквенные ники..."))
    if not (nicks := await find_nicks(random.choice([6, 7]) if is_free else 5, strict)):
        return await c.message.edit_text("😔 Ничего не нашлось, нажмите ещё раз!", reply_markup=menu(c.from_user.id in vip_users))
    await c.message.edit_text(f"✨ **Свободные ники:**\n\n" + "\n".join(f"- {BT}{n}{BT}" for n in nicks), parse_mode="Markdown", reply_markup=menu(c.from_user.id in vip_users))

async def main(): await dp.start_polling(bot)
asyncio.run(main())
