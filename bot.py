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
REF_GOAL, COOLDOWN, ADMIN_IDS = 3, 3, {7388049934}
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
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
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
                gifts = data.get("result", {}).get("gifts", ())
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
        style = random.choice(("ccvcv", "cvccv", "cvcvc"))
        if style == "ccvcv":
            w = f"{c()}{c()}{v()}{c()}{v()}"
        elif style == "cvccv":
            w = f"{c()}{v()}{c()}{c()}{v()}"
        else:
            w = f"{c()}{v()}{c()}{v()}{c()}"
        if sum(1 for ch in w if ch in HARD) <= 1:
            return w
    return f"{c()}{v()}{c()}{v()}{c()}"


def make_free_word() -> str:
    c = lambda: random.choice(CONS)
    v = lambda: random.choice(VOWS)
    n = random.choice((6, 7))
    w = "".join(c() if i % 2 == 0 else v() for i in range(n))
    if random.random() < 0.3:
        pos = random.randint(2, n - 2)
        w = w[:pos] + UND + w[pos:]
    return w


async def is_completely_free(s: aiohttp.ClientSession, nick: str) -> bool:
    global last_status_code
    req_headers = {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept-Language": "en-US,en;q=0.9",
    }

    tme_url = f"https:{SEP}{SEP}t.me{SEP}{nick}"
    try:
        async with s.get(
            tme_url,
            headers=req_headers,
            timeout=aiohttp.ClientTimeout(total=5),
        ) as r:
            if r.status == 200:
                html_tme = await r.text()
                if "tgme_page_title" in html_tme or "tgme_page_extra" in html_tme:
                    last_status_code = f"занят аккаунтом/каналом (@{nick})"
                    return False
                if "tgme_action_button_new" not in html_tme:
                    last_status_code = "ошибка ответа t.me"
                    return False
            elif r.status == 429:
                last_status_code = "t.me лимит (пауза 20с)"
                await asyncio.sleep(20)
                return False
            else:
                last_status_code = f"t.me статус {r.status}"
                return False
    except Exception:
        last_status_code = "таймаут t.me"
        await asyncio.sleep(2)
        return False

    frag_url = f"https:{SEP}{SEP}fragment.com{SEP}username{SEP}{nick}"
    try:
        async with s.get(
            frag_url,
            headers=req_headers,
            timeout=aiohttp.ClientTimeout(total=5),
        ) as r:
            if r.status == 200:
                html_f = (await r.text()).lower()
                blocked_markers = (
                    "tm-status-avail",
                    "tm-status-taken",
                    "tm-status-unavail",
                    "place a bid",
                    "minimum bid",
                    "buy now",
                    "auction",
                    "sold",
                    "unavailable",
                    "taken",
                    "on auction",
                    "for sale",
                )
                if any(marker in html_f for marker in blocked_markers):
                    last_status_code = f"занят/аукцион Fragment (@{nick})"
                    return False
            elif r.status == 429:
                last_status_code = "Fragment лимит (пауза 20с)"
                await asyncio.sleep(20)
                return False
            else:
                last_status_code = f"Fragment статус {r.status}"
                return False
    except Exception:
        last_status_code = "таймаут Fragment"
        await asyncio.sleep(2)
        return False

    await asyncio.sleep(0.5)
    try:
        await bot.get_chat(f"@{nick}")
        last_status_code = f"занят в Telegram API (@{nick})"
        return False
    except Exception as e:
        err = str(e).lower()
        if "flood" in err or "retry after" in err:
            match = re.search(r"(\d+)", err)
            wait_sec = int(match.group(1)) + 3 if match else 20
            last_status_code = f"FloodWait API (сплю {wait_sec}с)"
            await asyncio.sleep(wait_sec)
            return False
        if "chat not found" not in err and "username not occupied" not in err:
            last_status_code = f"ошибка API: {err[:25]}"
            return False

    last_status_code = f"100% СВОБОДЕН (@{nick})"
    return True


async def background_worker():
    global last_status_code
    connector = aiohttp.TCPConnector(limit=10)
    async with aiohttp.ClientSession(connector=connector) as s:
        while True:
            try:
                if len(nick_cache.get("rare", ())) < 60:
                    cand = make_rare_5()
                    if cand not in nick_cache["rare"] and await is_completely_free(s, cand):
                        nick_cache["rare"].append(cand)
                        save_cache()
                    await asyncio.sleep(random.uniform(0.9, 1.6))

                if len(nick_cache.get("free", ())) < 40:
                    cand = make_free_word()
                    if cand not in nick_cache["free"] and await is_completely_free(s, cand):
                        nick_cache["free"].append(cand)
                        save_cache()
                    await asyncio.sleep(random.uniform(0.9, 1.6))

                if len(nick_cache.get("rare", ())) >= 60 and len(nick_cache.get("free", ())) >= 40:
                    last_status_code = "база полная (ожидание)"
                    await asyncio.sleep(8)

            except Exception:
                await asyncio.sleep(3)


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
        rows.append([Btn(text="⭐ Купить VIP (50 ⭐)", callback_data="buy_vip")])
        rows.append([Btn(text="🎁 Бесплатный VIP за друзей", callback_data="ref_info")])
    return Kb(inline_keyboard=rows)


@dp.message(Command("stats"))
async def cmd_stats(m: types.Message):
    if m.from_user.id in ADMIN_IDS:
