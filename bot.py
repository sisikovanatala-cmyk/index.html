import asyncio, json, logging, os, random, time, aiohttp
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton as Btn, InlineKeyboardMarkup as Kb, LabeledPrice

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SEP = chr(47)
REF_GOAL, COOLDOWN, ADMIN_IDS = 3, 10, {7308049934}
DATA_FILE = "bot_data.json"
logging.basicConfig(level=logging.INFO)
bot, dp = Bot(token=BOT_TOKEN), Dispatcher()

def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                return (
                    set(d.get("vip", [])) | ADMIN_IDS,
                    set(d.get("known", [])) | ADMIN_IDS,
                    set(d.get("paid", [])),
                    {int(k): set(v) for k, v in d.get("refs", {}).items()}
                )
        except Exception:
            pass
    return set(ADMIN_IDS), set(ADMIN_IDS), set(), {}

def save_data():
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "vip": list(vip_users),
                "known": list(known_users),
                "paid": list(paid_users),
                "refs": {str(k): list(v) for k, v in referrals.items()}
            }, f)
    except Exception:
        pass

vip_users, known_users, paid_users, referrals = load_data()
last_search = {}
CONS, VOWS, HARD = list("bcdfghjklmnpqrstvwxz"), list("aeiouy"), set("qwxzy")

BRAND_C1 = list("bdfghjklmnprstvwz")
BRAND_C2 = list("klmnprstvz")
BRAND_V = list("aeiou")
RARE_C = list("bcdfghjklmnprstvz")
RARE_V = list("aeiou")
TAILS = ["ex", "ox", "ix", "on", "ar", "us", "is", "al", "el", "ax", "en", "in", "an", "or", "er"]

async def has_valid_gift(user_id: int) -> bool:
    url = f"https:{SEP}{SEP}api.telegram.org{SEP}bot{BOT_TOKEN}{SEP}getUserGifts"
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(url, json={"user_id": user_id, "limit": 20}, timeout=aiohttp.ClientTimeout(total=5)) as r:
                data = await r.json()
                if not data.get("ok"):
                    return False
                gifts = data.get("result", {}).get("gifts", [])
                if not gifts:
                    return False
                for g in gifts:
                    if g.get("type") == "unique":
                        return True
                    if g.get("gift", {}).get("star_count", 0) >= 15:
                        return True
                return False
    except Exception:
        return False

def make_word(n: int, rare: bool = False) -> str:
    if rare:
        mode = random.random()
        c1 = random.choice(RARE_C)
        c2 = random.choice([c for c in RARE_C if c != c1])
        c3 = random.choice([c for c in BRAND_C1 if c not in (c1, c2)])
        v1 = random.choice(RARE_V)
        v2 = random.choice([v for v in RARE_V if v != v1])

        if mode < 0.20:
            return f"{c1}{v1}{c1}{v2}{c1}"
        elif mode < 0.40:
            return f"{c1}{v1}{c2}{c2}{v2}" if random.random() < 0.5 else f"{c1}{v1}{v1}{c2}{c3}"
        elif mode < 0.70:
            tail = random.choice(TAILS)
            return f"{c1}{v1}{c2}{tail}"
        else:
            prefix = random.choice(["ton", "vip", "pro", "lux", "zen", "neo", "sky", "top", "fox", "rex", "max", "bit", "pay", "sol", "eth"])
            return f"{prefix}{v1}{c1}"

    if n == 5:
        while True:
            w = f"{random.choice(CONS)}{random.choice(VOWS)}{random.choice(CONS)}{random.choice(VOWS)}{random.choice(CONS)}"
            if sum(1 for c in w if c in HARD) <= 2:
                return w
    b = "".join(random.choice(CONS if i % 2 == 0 else VOWS) for i in range(n))
    return b[:(p := random.randint(2, n - 2))] + "_" + b[p + 1:] if random.random() < 0.75 else b

async def chk_nick(s: aiohttp.ClientSession, nick: str, strict: bool = False) -> bool:
    if nick.startswith(("xx", "yy", "zz", "qq")) or "__" in nick or nick.endswith("_"):
        return False
    need_web_fallback = False
    try:
        await bot.get_chat(f"@{nick}")
        return False
    except Exception as e:
        err = str(e).lower()
        if "flood" in err or "retry after" in err:
            need_web_fallback = True
        elif "chat not found" not in err and "username not occupied" not in err:
            return False

    if need_web_fallback:
        try:
            t_url = f"https:{SEP}{SEP}t.me{SEP}{nick}"
            async with s.get(t_url, timeout=aiohttp.ClientTimeout(total=3)) as r:
                if r.status != 200:
                    return False
                t_html = (await r.text()).lower()
                if "tgme_page_title" in t_html or "tgme_page_extra" in t_html:
                    return False
        except Exception:
            return False

    if strict:
        try:
            f_url = f"https:{SEP}{SEP}fragment.com{SEP}username{SEP}{nick}"
            async with s.get(f_url, timeout=aiohttp.ClientTimeout(total=4)) as r:
                if r.status != 200:
                    return False
                h = (await r.text()).lower()
                if "tm-status-unavail" not in h:
                    return False
        except Exception:
            return False
    return True

async def find_nicks(length: int, strict: bool = False, rare: bool = False) -> list[str]:
    found = []
    attempts = 25 if rare else (12 if strict else 8)
    batch_size = 15 if rare else 12
    target_count = 3 if rare else 4
    async with aiohttp.ClientSession(headers={"User-Agent": "Mozilla/5.0"}) as s:
        for _ in range(attempts):
            cands = list({make_word(length, rare=rare) for _ in range(batch_size)})
            res = await asyncio.gather(*(chk_nick(s, c, strict=strict) for c in cands))
            for c, ok in zip(cands, res):
                if ok and c not in found:
                    found.append(c)
                    if len(found) >= target_count:
                        return found
            await asyncio.sleep(0.1)
    return found

def check_cd(uid: int) -> int:
    if uid in ADMIN_IDS:
        return 0
    if (p := time.time() - last_search.get(uid, 0)) < COOLDOWN:
        return int(COOLDOWN - p) + 1
    last_search[uid] = time.time()
    return 0

def menu(vip: bool = False) -> Kb:
    rows = [[Btn(text="🆓 Найти ник (6-7 букв)", callback_data="find_free")]]
    if vip:
        rows.append([Btn(text="⚡ Обычная проверка 5-букв", callback_data="find_vip")])
        rows.append([Btn(text="🛡️ Сильная проверка 5-букв", callback_data="find_vip_strict")])
        rows.append([Btn(text="💎 Редкие юзернеймы", callback_data="find_rare")])
    else:
        rows.append([Btn(text="👑 Купить VIP (50 ⭐)", callback_data="buy_vip")])
        rows.append([Btn(text="🎁 Бесплатный VIP за друзей", callback_data="ref_info")])
    return Kb(inline_keyboard=rows)

@dp.message(Command("stats"))
async def cmd_stats(m: types.Message):
    if m.from_user.id in ADMIN_IDS:
        await m.answer(f"📊 Всего: **{len(known_users)}** | VIP: **{len(vip_users)}** | Оплат: **{len(paid_users)}**", parse_mode="Markdown")

@dp.message(CommandStart())
async def cmd_start(m: types.Message):
    uid, args = m.from_user.id, m.text.split(maxsplit=1)
    is_new = uid not in known_users
    if is_new:
        known_users.add(uid)
        save_data()

    if is_new and len(args) > 1 and args[1].isdigit() and int(args[1]) != uid:
        inv = int(args[1])
        s = referrals.setdefault(inv, set())
        if uid not in s and inv not in vip_users:
            s.add(uid)
            save_data()
            if len(s) < REF_GOAL:
                try:
                    await bot.send_message(inv, f"👤 Новый друг перешёл по ссылке! Прогресс: **{len(s)}/{REF_GOAL}**", parse_mode="Markdown")
                except Exception:
                    pass
            else:
                checks = await asyncio.gather(*(has_valid_gift(ref_id) for ref_id in s))
                valid_refs = {ref_id for ref_id, ok in zip(s, checks) if ok}
                if len(valid_refs) >= REF_GOAL:
                    vip_users.add(inv)
                    save_data()
                    try:
                        await bot.send_message(inv, "🎉 **Поздравляем!** Все 3 приглашённых друга прошли проверку — **VIP активирован!**", parse_mode="Markdown")
                    except Exception:
                        pass
                else:
                    bad_count = len(s) - len(valid_refs)
                    referrals[inv] = valid_refs
                    save_data()
                    try:
                        await bot.send_message(
                            inv,
                            f"❌ **Проверка 3/3 не пройдена!**\n\n"
                            f"Из 3 приглашённых аккаунтов **{bad_count}** оказались без подарка (нужен открытый подарок от Мишки за 15 ⭐ до Пепе).\n"
                            f"Пустые аккаунты аннулированы. Текущий прогресс: **{len(valid_refs)}/{REF_GOAL}**.",
                            parse_mode="Markdown"
                        )
                    except Exception:
                        pass

    await m.answer("💎 **NickRadar** — поиск свободных юзернеймов!\n\nВыберите действие:", parse_mode="Markdown", reply_markup=menu(uid in vip_users))

@dp.callback_query(F.data.in_({"ref_info", "back_main", "buy_vip"}))
async def cb_nav(c: types.CallbackQuery):
    if c.data == "buy_vip":
        await c.message.answer_invoice(
            title="👑 VIP NickRadar",
            description="Поиск 5-буквенных и редких ников (оценка от 10 TON)",
            payload="vip",
            currency="XTR",
            prices=[LabeledPrice(label="VIP доступ", amount=50)]
        )
    elif c.data == "ref_info":
        me = await bot.get_me()
        cnt = len(referrals.get(c.from_user.id, set()))
        ref_link = f"https:{SEP}{SEP}t.me{SEP}{me.username}?start={c.from_user.id}"
