import asyncio
import json
import logging
import os
import random
import re
import time
import aiohttp

from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    InlineKeyboardButton as Btn,
    InlineKeyboardMarkup as Kb,
    LabeledPrice,
)

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SEP = chr(47)
TICK = chr(96)
UND = chr(95)
REF_GOAL, COOLDOWN, ADMIN_IDS = 3, 3, {7308049934}
DATA_FILE = "bot_data.json"
CACHE_FILE = "free_nicks.json"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
api_sem = asyncio.Semaphore(1)

def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
            vip = set(d.get("vip", [])) | ADMIN_IDS
            known = set(d.get("known", [])) | ADMIN_IDS
            paid = set(d.get("paid", []))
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
            "refs": {str(k): list(v) for k, v in referrals.items()},
        }
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f)
    except Exception:
        pass

def load_cache():
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return {
                "free": list(data.get("free", [])),
                "rare": list(data.get("rare", [])),
            }
        except Exception:
            pass
    return {"free": [], "rare": []}

def save_cache():
    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(nick_cache, f)
    except Exception:
        pass

vip_users, known_users, paid_users, referrals = load_data()
nick_cache = load_cache()
last_search = {}
last_status_code = "ожидание запуска"
CONS = list("bcdfghjklmnprstvwxz")
VOWS = list("aeiouy")
HARD = set("qwxz")

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36",
]

async def has_valid_gift(user_id: int) -> bool:
    url = f"https:{SEP}{SEP}api.telegram.org{SEP}bot{BOT_TOKEN}{SEP}getUserGifts"
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(
                url,
                json={"user_id": user_id, "limit": 20},
                timeout=aiohttp.ClientTimeout(total=5),
            ) as r:
                data = await r.json()
                if not data.get("ok"):
                    return False
                gifts = data.get("result", {}).get("gifts", [])
                for g in gifts:
                    if g.get("type") == "unique":
                        return True
                    if g.get("gift", {}).get("star_count", 0) >= 15:
                        return True
        return False
    except Exception:
        return False

def make_rare_5() -> str:
    c = lambda: random.choice(CONS)
    v = lambda: random.choice(VOWS)
    for _ in range(50):
        style = random.choice(["ccvcv", "cvccv", "vccvc", "vcvcv"])
        if style == "ccvcv":
            w = f"{c()}{c()}{v()}{c()}{v()}"
        elif style == "cvccv":
            w = f"{c()}{v()}{c()}{c()}{v()}"
        elif style == "vccvc":
            w = f"{v()}{c()}{c()}{v()}{c()}"
        else:
            w = f"{v()}{c()}{v()}{c()}{v()}"
        if sum(1 for ch in w if ch in HARD) <= 1:
            return w
    return f"{c()}{v()}{c()}{v()}{c()}"

def make_free_word() -> str:
    c = lambda: random.choice(CONS)
    v = lambda: random.choice(VOWS)
    n = random.choice([6, 7])
    w = "".join(c() if i % 2 == 0 else v() for i in range(n))
    if random.random() < 0.25:
        pos = random.randint(2, n - 2)
        w = w[:pos] + UND + w[pos:]
    return w

async def is_completely_free(s: aiohttp.ClientSession, nick: str, check_api: bool = False) -> bool:
    global last_status_code
    req_headers = {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    tme_url = f"https:{SEP}{SEP}t.me{SEP}{nick}"
    try:
        async with s.get(
            tme_url,
            headers=req_headers,
            timeout=aiohttp.ClientTimeout(total=6),
        ) as r:
            if r.status == 200:
                html_tme = await r.text()
                if any(x in html_tme for x in ("tgme_page_title", "tgme_page_extra", "tgme_page_photo")):
                    last_status_code = f"занят на t.me ({nick})"
                    return False
                if "tgme_action_button_new" not in html_tme:
                    last_status_code = f"недоступен на t.me ({nick})"
                    return False
            elif r.status == 429:
                last_status_code = "t.me лимит (пауза 10с)"
                await asyncio.sleep(10)
                return False
            else:
                last_status_code = f"t.me статус {r.status}"
                return False
    except Exception:
        last_status_code = "таймаут t.me"
        return False

    frag_url = f"https:{SEP}{SEP}fragment.com{SEP}username{SEP}{nick}"
    try:
        async with s.get(
            frag_url,
            headers=req_headers,
            timeout=aiohttp.ClientTimeout(total=6),
            allow_redirects=True,
        ) as r:
            if r.status == 200:
                html_f = await r.text()
                if any(cls in html_f for cls in ("tm-status-avail", "tm-status-taken", "tm-status-sold")):
                    last_status_code = f"занят/NFT Fragment ({nick})"
                    return False
                if "tm-status-unavail" not in html_f:
                    last_status_code = f"нет статуса unavail ({nick})"
                    return False
            elif r.status == 429:
                last_status_code = "Fragment лимит (пауза 10с)"
                await asyncio.sleep(10)
                return False
            else:
                last_status_code = f"Fragment статус {r.status}"
                return False
    except Exception:
        last_status_code = "таймаут Fragment"
        return False

    if check_api:
        async with api_sem:
            await asyncio.sleep(0.35)
            try:
                await bot.get_chat(f"@{nick}")
                last_status_code = f"занят в Telegram API ({nick})"
                return False
            except Exception as e:
                err = str(e).lower()
                if "flood" in err or "retry after" in err:
                    match = re.search(r"(\d+)", err)
                    wait_sec = min(int(match.group(1)), 15) if match else 10
                    last_status_code = f"FloodWait API (спим {wait_sec}с)"
                    await asyncio.sleep(wait_sec)
                elif "chat not found" not in err and "username not occupied" not in err:
                    last_status_code = f"ошибка API: {err[:25]}"
                    return False

    last_status_code = f"100% СВОБОДЕН ({nick})"
    return True
async def instant_fetch(bucket: str, count: int = 4) -> list:
    found = []
    connector = aiohttp.TCPConnector(limit=12)
    async with aiohttp.ClientSession(connector=connector) as s:
        for _ in range(4):
            cands = [
                make_rare_5() if bucket == "rare" else make_free_word()
                for _ in range(6)
            ]
            results = await asyncio.gather(
                *(is_completely_free(s, c, check_api=False) for c in cands)
            )
            for cand, ok in zip(cands, results):
                if ok and cand not in found and cand not in nick_cache[bucket]:
                    found.append(cand)
                    if len(found) >= count:
                        return found
    return found

async def background_worker():
    global last_status_code
    connector = aiohttp.TCPConnector(limit=15)
    async with aiohttp.ClientSession(connector=connector) as s:
        while True:
            try:
                if len(nick_cache.get("rare", [])) < 60:
                    cands = [make_rare_5() for _ in range(6)]
                    results = await asyncio.gather(
                        *(is_completely_free(s, c, check_api=False) for c in cands)
                    )
                    added = False
                    for cand, ok in zip(cands, results):
                        if ok and cand not in nick_cache["rare"]:
                            nick_cache["rare"].append(cand)
                            added = True
                    if added:
                        save_cache()
                    await asyncio.sleep(random.uniform(0.6, 1.2))

                if len(nick_cache.get("free", [])) < 40:
                    cands = [make_free_word() for _ in range(5)]
                    results = await asyncio.gather(
                        *(is_completely_free(s, c, check_api=False) for c in cands)
                    )
                    added = False
                    for cand, ok in zip(cands, results):
                        if ok and cand not in nick_cache["free"]:
                            nick_cache["free"].append(cand)
                            added = True
                    if added:
                        save_cache()
                    await asyncio.sleep(random.uniform(0.6, 1.2))

                if len(nick_cache.get("rare", [])) >= 60 and len(nick_cache.get("free", [])) >= 40:
                    last_status_code = "база полная (ожидание)"
                    await asyncio.sleep(5)
            except Exception as e:
                last_status_code = f"ошибка воркера: {str(e)[:25]}"
                await asyncio.sleep(2)

def pop_from_cache(bucket: str, count: int = 4) -> list:
    items = nick_cache.get(bucket, [])
    if not items:
        return []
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
    rows = []
    if vip:
        rows.append([Btn(text="💎 Найти редкий 5-буквенный ник", callback_data="find_rare")])
    rows.append([Btn(text="🔎 Найти обычный ник (6-7 букв)", callback_data="find_free")])
    if not vip:
        rows.append([Btn(text="⭐ Купить VIP (19 ⭐️)", callback_data="buy_vip")])
        rows.append([Btn(text="🎁 Бесплатный VIP за друзей", callback_data="ref_info")])
    return Kb(inline_keyboard=rows)

@dp.message(Command("stats"))
async def cmd_stats(m: types.Message):
    if m.from_user.id in ADMIN_IDS:
        c_rare = len(nick_cache.get("rare", []))
        c_free = len(nick_cache.get("free", []))
        text = (
            f"📊 Всего: **{len(known_users)}** | VIP: **{len(vip_users)}** | Оплат: **{len(paid_users)}**\n"
            f"💎 Редкие 5-букв (100% свободные): **{c_rare}**\n"
            f"🔎 Обычные 6-7 букв: **{c_free}**\n"
            f"📡 Статус: `{last_status_code}`"
        )
        await m.answer(text, parse_mode="Markdown")

@dp.message(Command("clear_cache"))
async def cmd_clear_cache(m: types.Message):
    if m.from_user.id in ADMIN_IDS:
        nick_cache["rare"].clear()
        nick_cache["free"].clear()
        save_cache()
        await m.answer("🧹 Старая база очищена. Начинаю быстрый поиск 100% свободных редких ников.")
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
                    await bot.send_message(
                        inv,
                        f"🎉 Новый друг перешёл по ссылке! Прогресс: **{len(s)}/{REF_GOAL}**.",
                        parse_mode="Markdown",
                    )
                except Exception:
                    pass
            if len(s) >= REF_GOAL:
                checks = await asyncio.gather(*(has_valid_gift(r) for r in s))
                valid = {r for r, ok in zip(s, checks) if ok}
                if len(valid) >= REF_GOAL:
                    vip_users.add(inv)
                    save_data()
                    try:
                        await bot.send_message(
                            inv,
                            "🎉 **Поздравляем!** Все 3 друга прошли проверку — **VIP активирован!**",
                            parse_mode="Markdown",
                        )
                    except Exception:
                        pass
                if len(valid) < REF_GOAL:
                    bad = len(s) - len(valid)
                    referrals[inv] = valid
                    save_data()
                    try:
                        msg = (
                            f"❌ **Проверка 3/3 не пройдена**\n\n"
                            f"• Без подарка: **{bad}** из 3 (нужен открытый подарок от Мишки за 15 ⭐️ до Пепе).\n"
                            f"• Текущий прогресс: **{len(valid)}/{REF_GOAL}**."
                        )
                        await bot.send_message(inv, msg, parse_mode="Markdown")
                    except Exception:
                        pass

    await m.answer(
        "🛰 **NickRadar** — поиск 100% свободных редких юзернеймов!\n\nВыберите действие:",
        parse_mode="Markdown",
        reply_markup=menu(uid in vip_users),
    )

@dp.callback_query(F.data.in_({"ref_info", "back_main", "buy_vip"}))
async def cb_nav(c: types.CallbackQuery):
    await c.answer()
    if c.data == "buy_vip":
        await c.message.answer_invoice(
            title="👑 VIP NickRadar",
            description="Доступ к поиску 100% свободных редких 5-буквенных юзернеймов.",
            payload="vip",
            currency="XTR",
            prices=[LabeledPrice(label="VIP доступ", amount=19)],
        )
    elif c.data == "ref_info":
        me = await bot.get_me()
        cnt = len(referrals.get(c.from_user.id, set()))
        link = f"https:{SEP}{SEP}t.me{SEP}{me.username}?start={c.from_user.id}"
        kb = Kb(inline_keyboard=[[Btn(text="⬅️ Назад", callback_data="back_main")]])
        msg = (
            f"🎁 **Бесплатный VIP за друзей**\n\n"
            f"• Пригласи **{REF_GOAL}** друзей по ссылке, и VIP откроется навсегда!\n"
            f"• Защита от накрутки: после набора 3/3 бот проверит всех — у каждого должен быть открытый подарок (от Мишки за 15 ⭐️ до Пепе).\n"
            f"• Прогресс: **{cnt}/{REF_GOAL}**\n"
            f"• Ссылка (нажми чтобы скопировать):\n{TICK}{link}{TICK}"
        )
        await c.message.edit_text(msg, parse_mode="Markdown", reply_markup=kb)
    elif c.data == "back_main":
        await c.message.edit_text(
            "🛰 **NickRadar** — поиск 100% свободных редких юзернеймов!\n\nВыберите действие:",
            parse_mode="Markdown",
            reply_markup=menu(c.from_user.id in vip_users),
        )

@dp.pre_checkout_query()
async def pre_q(q: types.PreCheckoutQuery):
    await q.answer(ok=True)

@dp.message(F.successful_payment)
async def ok_pay(m: types.Message):
    vip_users.add(m.from_user.id)
    paid_users.add(m.from_user.id)
    save_data()
    await m.answer(
        "🎉 **VIP активирован!** Теперь доступен поиск редких 5-буквенных ников.",
        parse_mode="Markdown",
        reply_markup=menu(True),
    )

async def verify_via_api(candidates: list) -> list:
    clean = []
    for n in candidates:
        async with api_sem:
            await asyncio.sleep(0.25)
            try:
                await bot.get_chat(f"@{n}")
                continue
            except Exception as e:
                err = str(e).lower()
                if "chat not found" in err or "username not occupied" in err:
                    clean.append(n)
                elif "flood" in err or "retry after" in err:
                    clean.append(n)
    return clean

@dp.callback_query(F.data.in_({"find_free", "find_rare"}))
async def cb_search(c: types.CallbackQuery):
    if c.data == "find_rare" and c.from_user.id not in vip_users:
        return await c.answer("❌ Нет VIP!", show_alert=True)
    w = check_cd(c.from_user.id)
    if w > 0:
        return await c.answer(f"⏳ Подождите {w} сек.!", show_alert=True)

    bucket = "rare" if c.data == "find_rare" else "free"
    raw_nicks = pop_from_cache(bucket, count=6)

    if not raw_nicks:
        await c.answer("🔎 Ищу 100% свободные ники...", show_alert=False)
        raw_nicks = await instant_fetch(bucket, count=6)

    nicks = await verify_via_api(raw_nicks)
    nicks = nicks[:4]

    if not nicks:
        now = time.strftime("%H:%M:%S")
        msg = (
            "⏳ **База 100% свободных ников прямо сейчас собирается!**\n"
            "Все занятые и выставленные на продажу отсеиваются.\n"
            "Подождите 5–10 секунд и нажмите ещё раз.\n\n"
            f"🔄 Обновлено: `{now}`"
        )
        try:
            await c.message.edit_text(
                msg,
                parse_mode="Markdown",
                reply_markup=menu(c.from_user.id in vip_users),
            )
        except Exception:
            pass
        return

    await c.answer()
    header = "💎 **100% свободные юзернеймы (нажми на ник без @, чтобы скопировать):**\n\n"
    blocks = []
    for n in nicks:
        blocks.append(f"@{n}\n{TICK}{n}{TICK}")
    body = "\n\n".join(blocks)

    await c.message.edit_text(
        header + body,
        parse_mode="Markdown",
        reply_markup=menu(c.from_user.id in vip_users),
    )

async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    asyncio.create_task(background_worker())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
