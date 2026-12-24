import asyncio, json, logging, os, random, time, aiohttp
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton as Btn, InlineKeyboardMarkup as Kb, LabeledPrice

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SEP = chr(47)
TICK = chr(96)
REF_GOAL, COOLDOWN, ADMIN_IDS = 3, 5, {7308049934}
DATA_FILE = "bot_data.json"
CACHE_FILE = "free_nicks.json"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
            vip = set(d.get("vip", ())) | ADMIN_IDS
            known = set(d.get("known", ())) | ADMIN_IDS
            paid = set(d.get("paid", ()))
            refs = {int(k): set(v) for k, v in d.get("refs", {}).items()}
            return vip, known, paid, refs
        except Exception:
            pass
    return set(ADMIN_IDS), set(ADMIN_IDS), set(), {}

def save_data():
    try:
        payload = {
            "vip": list(vip_users),
            "known": list(known_users),
            "paid": list(paid_users),
            "refs": {str(k): list(v) for k, v in referrals.items()}
        }
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f)
    except Exception:
        pass

def load_cache():
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"free": list(), "vip": list(), "strict": list()}

def save_cache():
    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(nick_cache, f)
    except Exception:
        pass

vip_users, known_users, paid_users, referrals = load_data()
nick_cache = load_cache()
last_search = {}
last_status_code = "ещё не проверялось"

CONS = list("bcdfghjklmnprstvwxz")
VOWS = list("aeiouy")
HARD = set("qwxz")

async def has_valid_gift(user_id: int) -> bool:
    url = f"https:{SEP}{SEP}api.telegram.org{SEP}bot{BOT_TOKEN}{SEP}getUserGifts"
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(url, json={"user_id": user_id, "limit": 20}, timeout=aiohttp.ClientTimeout(total=5)) as r:
                data = await r.json()
                if not data.get("ok"):
                    return False
                gifts = data.get("result", {}).get("gifts", ())
                for g in gifts:
                    if g.get("type") == "unique":
                        return True
                    if g.get("gift", {}).get("star_count", 0) >= 15:
                        return True
                return False
    except Exception:
        return False

def make_word(n: int, strict: bool = False) -> str:
    c = lambda: random.choice(CONS)
    v = lambda: random.choice(VOWS)
    if n == 5:
        while True:
            if strict:
                style = random.choice(("ccvcv", "cvccv", "cvcvc"))
                if style == "ccvcv":
                    w = f"{c()}{c()}{v()}{c()}{v()}"
                if style == "cvccv":
                    w = f"{c()}{v()}{c()}{c()}{v()}"
                if style == "cvcvc":
                    w = f"{c()}{v()}{c()}{v()}{c()}"
            if not strict:
                w = f"{c()}{v()}{c()}{v()}{c()}"
            if sum(1 for ch in w if ch in HARD) <= 1:
                return w
    w = "".join(c() if i % 2 == 0 else v() for i in range(n))
    if random.random() < 0.75:
        pos = random.randint(2, n - 2)
        w = w[:pos] + "_" + w[pos:]
    return w

async def chk_nick(s: aiohttp.ClientSession, nick: str, strict: bool = False) -> bool:
    global last_status_code
    try:
        t_url = f"https:{SEP}{SEP}t.me{SEP}{nick}"
        async with s.get(t_url, timeout=aiohttp.ClientTimeout(total=6)) as r:
            last_status_code = str(r.status)
            if r.status != 200:
                return False
            html_t = await r.text()
            if "tgme_page_title" in html_t or "tgme_page_extra" in html_t:
                return False
    except Exception as e:
        last_status_code = f"err: {type(e).__name__}"
        return False

    if strict:
        try:
            f_url = f"https:{SEP}{SEP}fragment.com{SEP}username{SEP}{nick}"
            async with s.get(f_url, timeout=aiohttp.ClientTimeout(total=6)) as r:
                if r.status == 200:
                    html_f = (await r.text()).lower()
                    bad_tags = ("tm-status-avail", "tm-status-taken", "place a bid", "buy now", "auction", "sold")
                    if any(x in html_f for x in bad_tags):
                        return False
        except Exception:
            pass

    return True

async def background_worker():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9"
    }
    async with aiohttp.ClientSession(headers=headers) as s:
        while True:
            try:
                added = False
                if len(nick_cache.get("free", ())) < 50:
                    cands = list({make_word(random.choice((6, 7)), strict=False) for _ in range(8)})
                    res = await asyncio.gather(*(chk_nick(s, c, strict=False) for c in cands))
                    for c, ok in zip(cands, res):
                        if ok and c not in nick_cache["free"]:
                            nick_cache["free"].append(c)
                            added = True

                if len(nick_cache.get("vip", ())) < 50:
                    cands = list({make_word(5, strict=False) for _ in range(10)})
                    res = await asyncio.gather(*(chk_nick(s, c, strict=False) for c in cands))
                    for c, ok in zip(cands, res):
                        if ok and c not in nick_cache["vip"]:
                            nick_cache["vip"].append(c)
                            added = True

                if len(nick_cache.get("strict", ())) < 50:
                    cands = list({make_word(5, strict=True) for _ in range(10)})
                    res = await asyncio.gather(*(chk_nick(s, c, strict=True) for c in cands))
                    for c, ok in zip(cands, res):
                        if ok and c not in nick_cache["strict"]:
                            nick_cache["strict"].append(c)
                            added = True

                if added:
                    save_cache()
                await asyncio.sleep(0.35 if added else 1.5)
            except Exception:
                await asyncio.sleep(2)

def pop_from_cache(bucket: str, count: int = 4) -> list:
    items = nick_cache.get(bucket, list())
    if not items:
        return list()
    taken = items[:count]
    nick_cache[bucket] = items[count:]
    save_cache()
    return taken

def check_cd(uid: int) -> int:
    if uid in ADMIN_IDS:
        return 0
    p = time.time() - last_search.get(uid, 0)
    if p < COOLDOWN:
        return int(COOLDOWN - p) + 1
    last_search[uid] = time.time()
    return 0

def menu(vip: bool = False) -> Kb:
    rows = list()
    rows.append(list((Btn(text="🔎 Найти ник (6-7 букв)", callback_data="find_free"),)))
    if vip:
        rows.append(list((Btn(text="⚡ Быстрый поиск 5-букв", callback_data="find_vip"),)))
        rows.append(list((Btn(text="💎 Точный поиск 5-букв (100% свободные)", callback_data="find_vip_strict"),)))
    if not vip:
        rows.append(list((Btn(text="👑 Купить VIP (50 ⭐️)", callback_data="buy_vip"),)))
        rows.append(list((Btn(text="🎁 Бесплатный VIP за друзей", callback_data="ref_info"),)))
    return Kb(inline_keyboard=rows)

@dp.message(Command("stats"))
async def cmd_stats(m: types.Message):
    if m.from_user.id in ADMIN_IDS:
        c_free = len(nick_cache.get("free", ()))
        c_vip = len(nick_cache.get("vip", ()))
        c_str = len(nick_cache.get("strict", ()))
        text = (
            f"📊 Всего: **{len(known_users)}** | VIP: **{len(vip_users)}** | Оплат: **{len(paid_users)}**\n"
            f"📦 В копилке: 6-7б (**{c_free}**) | 5б (**{c_vip}**) | Точные 5б (**{c_str}**)\n"
            f"🌐 Последний ответ t.me: `{last_status_code}`"
        )
        await m.answer(text, parse_mode="Markdown")

@dp.message(CommandStart())
async def cmd_start(m: types.Message):
    uid = m.from_user.id
    parts = m.text.split(maxsplit=1)
    ref_arg = parts.pop() if len(parts) > 1 else ""
    is_new = uid not in known_users
    if is_new:
        known_users.add(uid)
        save_data()

    if is_new and ref_arg.isdigit() and int(ref_arg) != uid:
        inv = int(ref_arg)
        s = referrals.setdefault(inv, set())
        if uid not in s and inv not in vip_users:
            s.add(uid)
            save_data()
            if len(s) < REF_GOAL:
                try:
                    await bot.send_message(inv, f"👤 Новый друг перешёл по ссылке! Прогресс: **{len(s)}/{REF_GOAL}**.", parse_mode="Markdown")
                except Exception:
                    pass
            if len(s) >= REF_GOAL:
                checks = await asyncio.gather(*(has_valid_gift(r) for r in s))
                valid = {r for r, ok in zip(s, checks) if ok}
                if len(valid) >= REF_GOAL:
                    vip_users.add(inv)
                    save_data()
                    try:
                        await bot.send_message(inv, "🎉 **Поздравляем!** Все 3 друга прошли проверку — **VIP активирован!**", parse_mode="Markdown")
                    except Exception:
                        pass
                if len(valid) < REF_GOAL:
                    bad = len(s) - len(valid)
                    referrals[inv] = valid
                    save_data()
                    try:
                        msg = (
                            f"❌ **Проверка 3/3 не пройдена!**\n\n"
                            f"▪️ Без подарка: **{bad}** из 3 (нужен открытый подарок от Мишки за 15 ⭐️ до Пепе).\n"
                            f"▪️ Текущий прогресс: **{len(valid)}/{REF_GOAL}**."
                        )
                        await bot.send_message(inv, msg, parse_mode="Markdown")
                    except Exception:
                        pass

    await m.answer("📡 **NickRadar** — поиск свободных юзернеймов!\n\nВыберите действие:", parse_mode="Markdown", reply_markup=menu(uid in vip_users))

@dp.callback_query(F.data.in_({"ref_info", "back_main", "buy_vip"}))
async def cb_nav(c: types.CallbackQuery):
    if c.data == "buy_vip":
        await c.message.answer_invoice(
            title="👑 VIP NickRadar",
            description="Поиск свободных 5-буквенных юзернеймов",
            payload="vip",
            currency="XTR",
            prices=list((LabeledPrice(label="VIP доступ", amount=50),))
        )
    if c.data == "ref_info":
        me = await bot.get_me()
        cnt = len(referrals.get(c.from_user.id, set()))
        link = f"https:{SEP}{SEP}t.me{SEP}{me.username}?start={c.from_user.id}"
        kb = Kb(inline_keyboard=list((list((Btn(text="🔙 Назад", callback_data="back_main"),)),)))
        msg = (
            f"🎁 **Бесплатный VIP за друзей**\n\n"
            f"▪️ Пригласи **{REF_GOAL} друзей** по ссылке, и VIP откроется навсегда!\n"
            f"▪️ Защита от накрутки: после набора 3/3 бот проверит всех — у каждого должен быть открытый подарок (от Мишки за 15 ⭐️ до Пепе).\n"
            f"▪️ Прогресс: **{cnt}/{REF_GOAL}**\n"
            f"🔗 Ссылка (нажми чтобы скопировать):\n{TICK}{link}{TICK}"
        )
        await c.message.edit_text(msg, parse_mode="Markdown", reply_markup=kb)
    if c.data == "back_main":
        await c.message.edit_text("📡 **NickRadar** — поиск свободных юзернеймов!\n\nВыберите действие:", parse_mode="Markdown", reply_markup=menu(c.from_user.id in vip_users))
    await c.answer()

@dp.pre_checkout_query()
async def pre_q(q: types.PreCheckoutQuery):
    await q.answer(ok=True)

@dp.message(F.successful_payment)
async def ok_pay(m: types.Message):
    vip_users.add(m.from_user.id)
    paid_users.add(m.from_user.id)
    save_data()
    await m.answer("🎉 **VIP активирован!** Теперь доступен поиск 5-буквенных ников.", parse_mode="Markdown", reply_markup=menu(True))

@dp.callback_query(F.data.in_({"find_free", "find_vip", "find_vip_strict"}))
async def cb_search(c: types.CallbackQuery):
    if c.data != "find_free" and c.from_user.id not in vip_users:
        return await c.answer("❌ Нет VIP!", show_alert=True)
    w = check_cd(c.from_user.id)
    if w > 0:
        return await c.answer(f"⏳ Подождите {w} сек.!", show_alert=True)

    await c.answer()
    bucket = "free"
    if c.data == "find_vip":
        bucket = "vip"
    if c.data == "find_vip_strict":
        bucket = "strict"

    nicks = pop_from_cache(bucket, count=4)

    if not nicks:
        msg = (
            f"⏳ База свободных ников прямо сейчас пополняется в фоне!\n"
            f"Подождите 10–15 секунд и нажмите ещё раз.\n"
            f"(Статус соединения: {last_status_code})"
        )
        return await c.message.edit_text(msg, reply_markup=menu(c.from_user.id in vip_users))

    header = "✨ **Свободные ники (нажми чтобы скопировать):**\n\n"
    body = "\n".join(f"• {TICK}@{n}{TICK}" for n in nicks)
    await c.message.edit_text(header + body, parse_mode="Markdown", reply_markup=menu(c.from_user.id in vip_users))

async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    asyncio.create_task(background_worker())
    await dp.start_polling(bot)

asyncio.run(main())

