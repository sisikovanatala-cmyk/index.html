import asyncio, json, logging, os, random, time, aiohttp
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton as Btn, InlineKeyboardMarkup as Kb, LabeledPrice

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SEP = chr(47)
TICK = chr(96)
REF_GOAL, COOLDOWN, ADMIN_IDS = 3, 10, {7308049934}
DATA_FILE = "bot_data.json"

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

vip_users, known_users, paid_users, referrals = load_data()
last_search = {}

CLEAN_CONS = list("bcdfghjklmnprstv")
CLEAN_VOWS = list("aeiou")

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
def make_rare_word(length: int, rare_style: bool = False) -> str:
    c = lambda: random.choice(CLEAN_CONS)
    v = lambda: random.choice(CLEAN_VOWS)

    if length == 5:
        if rare_style:
            pattern = random.choice(("mirror", "repeat", "clean"))
            if pattern == "mirror":
                a, b, mid = c(), v(), c()
                return f"{a}{b}{mid}{b}{a}"
            if pattern == "repeat":
                a, b = c(), v()
                return f"{a}{b}{a}{b}{c()}"
        return f"{c()}{v()}{c()}{v()}{c()}"

    if length == 6:
        if random.random() < 0.4:
            a, b, mid = c(), v(), c()
            return f"{a}{b}{mid}{mid}{b}{a}"
        return f"{c()}{v()}{c()}{v()}{c()}{v()}"

    return f"{c()}{v()}{c()}{v()}{c()}{v()}{c()}"

async def chk_nick(s: aiohttp.ClientSession, nick: str) -> bool:
    try:
        await bot.get_chat(f"@{nick}")
        return False
    except Exception as e:
        err = str(e).lower()
        if "flood" in err or "retry after" in err:
            await asyncio.sleep(2)
            return False
        if "chat not found" not in err and "username not occupied" not in err:
            return False

    try:
        t_url = f"https:{SEP}{SEP}t.me{SEP}{nick}"
        async with s.get(t_url, timeout=aiohttp.ClientTimeout(total=4), allow_redirects=False) as r:
            if r.status != 200:
                return False
            html_t = (await r.text()).lower()
            if "tgme_page_title" in html_t or "tgme_page_extra" in html_t:
                return False
    except Exception:
        return False

    try:
        f_url = f"https:{SEP}{SEP}fragment.com{SEP}username{SEP}{nick}"
        async with s.get(f_url, timeout=aiohttp.ClientTimeout(total=5), allow_redirects=False) as r:
            if r.status != 200:
                return False
            html_f = (await r.text()).lower()
            if "tm-status-unavail" not in html_f:
                return False
            bad_tags = (
                "tm-status-avail",
                "tm-status-taken",
                "place a bid",
                "buy now",
                "auction",
                "minimum bid",
                "on auction",
                "sold"
            )
            if any(x in html_f for x in bad_tags):
                return False
    except Exception:
        return False

    return True

async def find_nicks(length: int, rare_style: bool = False) -> list:
    found = list()
    attempts, batch, target = (25, 6, 4) if length == 5 else (15, 6, 4)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept-Language": "en-US,en;q=0.9"
    }
    async with aiohttp.ClientSession(headers=headers) as s:
        for _ in range(attempts):
            cands = list({make_rare_word(length, rare_style=rare_style) for _ in range(batch)})
            res = await asyncio.gather(*(chk_nick(s, c) for c in cands))
            for c, ok in zip(cands, res):
                if ok and c not in found:
                    found.append(c)
                    if len(found) >= target:
                        return found
            await asyncio.sleep(0.35)
    return found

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
    rows.append(list((Btn(text="Редкий ник (6-7 букв)", callback_data="find_free"),)))
    if vip:
        rows.append(list((Btn(text="Редкие 5-букв (100% свободные)", callback_data="find_vip"),)))
        rows.append(list((Btn(text="Зеркальные 5-букв", callback_data="find_vip_rare"),)))
    if not vip:
        rows.append(list((Btn(text="Купить VIP (50 Stars)", callback_data="buy_vip"),)))
        rows.append(list((Btn(text="Бесплатный VIP за друзей", callback_data="ref_info"),)))
    return Kb(inline_keyboard=rows)

@dp.message(Command("stats"))
async def cmd_stats(m: types.Message):
    if m.from_user.id in ADMIN_IDS:
        text = f"Всего: **{len(known_users)}** | VIP: **{len(vip_users)}** | Оплат: **{len(paid_users)}**"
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
                    await bot.send_message(inv, f"Новый друг перешёл по ссылке! Прогресс: **{len(s)}/{REF_GOAL}**.", parse_mode="Markdown")
                except Exception:
                    pass
            if len(s) >= REF_GOAL:
                checks = await asyncio.gather(*(has_valid_gift(r) for r in s))
                valid = {r for r, ok in zip(s, checks) if ok}
                if len(valid) >= REF_GOAL:
                    vip_users.add(inv)
                    save_data()
                    try:
                        await bot.send_message(inv, "**Поздравляем!** Все 3 друга прошли проверку — **VIP активирован!**", parse_mode="Markdown")
                    except Exception:
                        pass
                if len(valid) < REF_GOAL:
                    bad = len(s) - len(valid)
                    referrals[inv] = valid
                    save_data()
                    try:
                        msg = (
                            f"**Проверка 3/3 не пройдена!**\n\n"
                            f"- Без подарка: **{bad}** из 3 (нужен открытый подарок от Мишки за 15 Stars до Пепе).\n"
                            f"- Текущий прогресс: **{len(valid)}/{REF_GOAL}**."
                        )
                        await bot.send_message(inv, msg, parse_mode="Markdown")
                    except Exception:
                        pass

    await m.answer("**NickRadar** — поиск редких свободных юзернеймов!\n\nВыберите действие:", parse_mode="Markdown", reply_markup=menu(uid in vip_users))

@dp.callback_query(F.data.in_({"ref_info", "back_main", "buy_vip"}))
async def cb_nav(c: types.CallbackQuery):
    if c.data == "buy_vip":
        await c.message.answer_invoice(
            title="VIP NickRadar",
            description="Поиск редких и зеркальных 5-буквенных юзернеймов",
            payload="vip",
            currency="XTR",
            prices=list((LabeledPrice(label="VIP доступ", amount=50),))
        )
    if c.data == "ref_info":
        me = await bot.get_me()
        cnt = len(referrals.get(c.from_user.id, set()))
        link = f"https:{SEP}{SEP}t.me{SEP}{me.username}?start={c.from_user.id}"
        kb = Kb(inline_keyboard=list((list((Btn(text="Назад", callback_data="back_main"),)),)))
        msg = (
            f"**Бесплатный VIP за друзей**\n\n"
            f"- Пригласи **{REF_GOAL} друзей** по ссылке, и VIP откроется навсегда!\n"
            f"- Защита от накрутки: после набора 3/3 бот проверит всех — у каждого должен быть открытый подарок (от Мишки за 15 Stars до Пепе).\n"
            f"- Прогресс: **{cnt}/{REF_GOAL}**\n"
            f"Ссылка (нажми чтобы скопировать):\n{TICK}{link}{TICK}"
        )
        await c.message.edit_text(msg, parse_mode="Markdown", reply_markup=kb)
    if c.data == "back_main":
        await c.message.edit_text("**NickRadar** — поиск редких свободных юзернеймов!\n\nВыберите действие:", parse_mode="Markdown", reply_markup=menu(c.from_user.id in vip_users))
    await c.answer()

@dp.pre_checkout_query()
async def pre_q(q: types.PreCheckoutQuery):
    await q.answer(ok=True)

@dp.message(F.successful_payment)
async def ok_pay(m: types.Message):
    vip_users.add(m.from_user.id)
    paid_users.add(m.from_user.id)
    save_data()
    await m.answer("**VIP активирован!** Теперь доступен поиск редких 5-буквенных ников.", parse_mode="Markdown", reply_markup=menu(True))

@dp.callback_query(F.data.in_({"find_free", "find_vip", "find_vip_rare"}))
async def cb_search(c: types.CallbackQuery):
    if c.data != "find_free" and c.from_user.id not in vip_users:
        return await c.answer("Нет VIP!", show_alert=True)
    w = check_cd(c.from_user.id)
    if w > 0:
        return await c.answer(f"Подождите {w} сек.!", show_alert=True)

    await c.answer()
    is_free = c.data == "find_free"
    rare_style = c.data == "find_vip_rare"

    status = "Подбираю редкие 6-7 буквенные ники (100% свободные)..."
    if not is_free and not rare_style:
        status = "Ищу редкие 5-буквенные ники (проверка Fragment)..."
    if rare_style:
        status = "Ищу редкие зеркальные 5-буквенные ники (100% свободные)..."

    await c.message.edit_text(status)
    nick_len = random.choice((6, 7)) if is_free else 5
    nicks = await find_nicks(nick_len, rare_style=rare_style)

    if not nicks:
        return await c.message.edit_text("Свободных редких ников не попалось, нажмите ещё раз!", reply_markup=menu(c.from_user.id in vip_users))

    header = "**100% свободные редкие ники (нажми чтобы скопировать):**\n\n"
    body = "\n".join(f"- {TICK}@{n}{TICK}" for n in nicks)
    await c.message.edit_text(header + body, parse_mode="Markdown", reply_markup=menu(c.from_user.id in vip_users))

async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

asyncio.run(main())
