import asyncio, logging, os, random, time, aiohttp
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SPONSORS = []
S, BT, DM, AT = chr(47), chr(96), chr(128142), chr(64)
WEBAPP_URL = f"https:{S}{S}sisikovanatala-cmyk.github.io{S}index.html{S}"
REF_GOAL, COOLDOWN, ADMIN_IDS = 3, 10, {7308649934}

logging.basicConfig(level=logging.INFO)
bot, dp = Bot(token=BOT_TOKEN), Dispatcher()
vip_users, known_users = {7308649934}, {7308649934}
paid_users, referrals, last_search = set(), {}, {}

CONS = list("bcdfghjklmnpqrstvwxz")
VOWS = list("aeiouy")
HARD = set("qwxzy")

def make_word(length: int) -> str:
    if length == 5:
        while True:
            if random.random() < 0.25:
                c1, v1, c2 = random.choice(CONS), random.choice(VOWS), random.choice(CONS)
                w = f"{c1}{v1}{c2}{v1}{c1}"
            else:
                w = "".join(random.choice(CONS if i % 2 == 0 else VOWS) for i in range(5))
            if sum(1 for ch in w if ch in HARD) <= 2:
                return w
    b = "".join(random.choice(CONS if i % 2 == 0 else VOWS) for i in range(length))
    if random.random() < 0.75:
        p = random.randint(2, length - 2)
        b = b[:p] + "_" + b[p + 1:]
    return b

async def check_tg_basic(session: aiohttp.ClientSession, nick: str) -> bool:
    try:
        async with session.get(f"https:{S}{S}t.me{S}{nick}", timeout=aiohttp.ClientTimeout(total=2)) as r:
            if r.status != 200:
                return False
            h = (await r.text()).lower()
            return "tgme_page_title" not in h and "tgme_page_extra" not in h and "you can contact" not in h
    except Exception:
        return False

async def check_frag_basic(session: aiohttp.ClientSession, nick: str) -> bool:
    try:
        async with session.get(f"https:{S}{S}fragment.com{S}username{S}{nick}", timeout=aiohttp.ClientTimeout(total=3)) as r:
            if r.status != 200:
                return False
            h = (await r.text()).lower()
            return "tm-status-unavail" in h or "unavailable" in h
    except Exception:
        return False

async def check_frag_strict(session: aiohttp.ClientSession, nick: str) -> bool:
    try:
        async with session.get(
            f"https:{S}{S}fragment.com{S}username{S}{nick}",
            timeout=aiohttp.ClientTimeout(total=4),
            allow_redirects=True
        ) as r:
            if r.status != 200:
                return False
            h = (await r.text()).lower()
            busy_markers = [
                "on auction",
                "available",
                "sold",
                "tm-status-avail",
                "tm-status-sold",
                "place a bid",
                "buy now",
                "minimum bid",
                "highest bid",
                "for sale"
            ]
            if any(marker in h for marker in busy_markers):
                return False
            return True
    except Exception:
        return False

async def check_tg_api_strict(nick: str) -> bool:
    try:
        await bot.get_chat(f"@{nick}")
        return False
    except Exception as e:
        err = str(e).lower()
        if "chat not found" in err or "username not occupied" in err:
            return True
        return False

async def find_free_nicks(length: int, count: int = 4, strict: bool = False) -> list[str]:
    found = []
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    attempts = 40 if strict else 15
    async with aiohttp.ClientSession(headers=headers) as session:
        for _ in range(attempts):
            cands = list({make_word(length) for _ in range(25)})
            tg_res = await asyncio.gather(*(check_tg_basic(session, c) for c in cands))
            tg_ok = [c for c, ok in zip(cands, tg_res) if ok and c not in found]
            if not tg_ok:
                continue

            if strict:
                frag_res = await asyncio.gather(*(check_frag_strict(session, c) for c in tg_ok))
                frag_ok = [c for c, ok in zip(tg_ok, frag_res) if ok]
                if not frag_ok:
                    continue
                api_res = await asyncio.gather(*(check_tg_api_strict(c) for c in frag_ok))
                for c, ok in zip(frag_ok, api_res):
                    if ok and c not in found:
                        found.append(c)
                        if len(found) >= count:
                            return found
            else:
                frag_res = await asyncio.gather(*(check_frag_basic(session, c) for c in tg_ok))
                for c, ok in zip(tg_ok, frag_res):
                    if ok and c not in found:
                        found.append(c)
                        if len(found) >= count:
                            return found
    return found

async def check_subs(uid: int) -> bool:
    for sp in SPONSORS:
        try:
            if (await bot.get_chat_member(sp["username"], uid)).status in ("left", "kicked"):
                return False
        except Exception:
            continue
    return True

def check_cd(uid: int) -> int:
    if uid in ADMIN_IDS:
        return 0
    now = time.time()
    p = now - last_search.get(uid, 0)
    if p < COOLDOWN:
        return int(COOLDOWN - p) + 1
    last_search[uid] = now
    return 0

def menu(vip: bool = False) -> InlineKeyboardMarkup:
    if vip:
        rows = [
            [InlineKeyboardButton(text="🔍 Найти свободный ник (6-7 букв)", callback_data="find_free")],
            [InlineKeyboardButton(text="⚡ Обычная проверка 5-букв (Быстро)", callback_data="find_vip")],
            [InlineKeyboardButton(text="🛡 Сильная проверка 5-букв (Без аукционов)", callback_data="find_vip_strict")]
        ]
    else:
        rows = [
            [InlineKeyboardButton(text="🔍 Найти свободный ник (6-7 букв)", callback_data="find_free")],
            [InlineKeyboardButton(text=f"{DM} Купить VIP (Поиск 5-буквенных ников)", callback_data="buy_vip")],
            [InlineKeyboardButton(text=f"🎁 Пригласить {REF_GOAL} друзей (VIP бесплатно)", callback_data="ref_info")]
        ]
    rows.append([InlineKeyboardButton(text="🌐 Открыть сканер NickRadar", web_app=types.WebAppInfo(url=f"{WEBAPP_URL}?vip={int(vip)}"))])
    return InlineKeyboardMarkup(inline_keyboard=rows)

@dp.message(Command("stats"))
async def cmd_stats(m: types.Message):
    if m.from_user.id in ADMIN_IDS:
        await m.answer(f"📊 **Статистика:**\n👤 Всего: **{len(known_users)}**\n{DM} VIP: **{len(vip_users)}**\n⭐ Оплат: **{len(paid_users)}**", parse_mode="Markdown")

@dp.message(CommandStart())
async def cmd_start(m: types.Message):
    uid, args = m.from_user.id, m.text.split(maxsplit=1)
    if uid not in known_users:
        known_users.add(uid)
        if len(args) > 1 and args[1].isdigit() and int(args[1]) != uid:
            inv = int(args[1])
            s = referrals.setdefault(inv, set())
            s.add(uid)
            if len(s) >= REF_GOAL and inv not in vip_users:
                vip_users.add(inv)
                try:
                    await bot.send_message(inv, f"🎉 **{REF_GOAL} друзей!** VIP активирован!", parse_mode="Markdown")
                except Exception:
                    pass
    if not await check_subs(uid):
        kb = [[InlineKeyboardButton(text=sp["title"], url=sp["url"])] for sp in SPONSORS] + [[InlineKeyboardButton(text="✅ Проверить", callback_data="check_sub")]]
        return await m.answer("📢 Подпишитесь на спонсоров:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await m.answer("📡 **NickRadar** — поиск свободных юзернеймов!\n\nВыберите действие:", parse_mode="Markdown", reply_markup=menu(uid in vip_users))

@dp.callback_query(F.data == "ref_info")
async def cb_ref(c: types.CallbackQuery):
    uid, me = c.from_user.id, await bot.get_me()
    await c.message.edit_text(f"🎁 **VIP за друзей!**\nСсылка:\n{BT}https:{S}{S}t.me{S}{me.username}?start={uid}{BT}\nПриглашено: **{len(referrals.get(uid, set()))}/{REF_GOAL}**", parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="back_main")]]))

@dp.callback_query(F.data == "back_main")
async def cb_back(c: types.CallbackQuery):
    await c.message.edit_text("📡 **NickRadar** — поиск свободных юзернеймов!\n\nВыберите действие:", parse_mode="Markdown", reply_markup=menu(c.from_user.id in vip_users))

@dp.callback_query(F.data == "check_sub")
async def cb_sub(c: types.CallbackQuery):
    if await check_subs(c.from_user.id):
        await c.message.edit_text("✅ Подписка подтверждена!", reply_markup=menu(c.from_user.id in vip_users))
    else:
        await c.answer("❌ Подпишитесь на все каналы!", show_alert=True)

@dp.callback_query(F.data == "find_free")
async def cb_free(c: types.CallbackQuery):
    if (w := check_cd(c.from_user.id)) > 0:
        return await c.answer(f"⏳ Подождите {w} сек.!", show_alert=True)
    await c.message.edit_text("🔍 Сканирую базу (6-7 букв)...")
    nicks = await find_free_nicks(random.choice([6, 7]), 4, strict=False)
    if not nicks:
        return await c.message.edit_text("😔 Не нашлось, нажмите ещё раз!", reply_markup=menu(c.from_user.id in vip_users))
    await c.message.edit_text(f"✨ **Свободные ники:**\n\n" + "\n".join(f"- {BT}{n}{BT}" for n in nicks), parse_mode="Markdown", reply_markup=menu(c.from_user.id in vip_users))

@dp.callback_query(F.data == "buy_vip")
async def cb_buy(c: types.CallbackQuery):
    await c.message.answer_invoice(title=f"{DM} VIP NickRadar", description="Поиск 5-буквенных ников", payload="vip_access", currency="XTR", prices=[LabeledPrice(label="VIP Доступ", amount=50)])
    await c.answer()

@dp.pre_checkout_query()
async def pre_q(q: types.PreCheckoutQuery):
    await q.answer(ok=True)

@dp.message(F.successful_payment)
async def ok_pay(m: types.Message):
