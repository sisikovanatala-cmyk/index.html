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
