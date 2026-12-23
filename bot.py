import asyncio, logging, os, random, time, aiohttp
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton as Btn, InlineKeyboardMarkup as Kb, LabeledPrice

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SEP = chr(47)
REF_GOAL, COOLDOWN, ADMIN_IDS = 3, 10, {7308049934,}
logging.basicConfig(level=logging.INFO)
bot, dp = Bot(token=BOT_TOKEN), Dispatcher()
vip_users, known_users, paid_users, referrals, last_search = {7308049934}, {7308049934}, set(), {}, {}
CONS, VOWS, HARD = list("bcdfghjklmnpqrstvwxz"), list("aeiouy"), set("qwxzy")

BRAND_C1 = list("bdfghjklmnprstvwz")
BRAND_C2 = list("klmnprstvz")
BRAND_V = list("aeiou")
RARE_C = list("bcdfghjklmnprstvz")
RARE_V = list("aeiou")
TAILS = ["ex", "ox", "ix", "on", "ar", "us", "is", "al", "el", "ax", "en", "in", "an", "or", "er"]

def make_word(n: int, rare: bool = False) -> str:
    if rare:
        # Разнообразные 5-буквенные паттерны (повторы, бренды, крипто-основы)
        mode = random.random()
        c1 = random.choice(RARE_C)
        c2 = random.choice([c for c in RARE_C if c != c1])
        c3 = random.choice([c for c in BRAND_C1 if c not in (c1, c2)])
        v1 = random.choice(RARE_V)
        v2 = random.choice([v for v in RARE_V if v != v1])

        if mode < 0.20:
            # Зеркальные и повторы: lalal, kakol, vavav
            return f"{c1}{v1}{c1}{v2}{c1}"
        elif mode < 0.40:
            # Двойная согласная или гласная: kallo, mivva, baalx
            return f"{c1}{v1}{c2}{c2}{v2}" if random.random() < 0.5 else f"{c1}{v1}{v1}{c2}{c3}"
        elif mode < 0.70:
            # Брендовый 5-буквенный ник с редким хвостом: velox, karon, zomir
            tail = random.choice(TAILS)
            return f"{c1}{v1}{c2}{tail}"
        else:
            # Крипто-основа на 5 букв: tonal, vipor, zenes, luxor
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
            async with s.get(t_url, timeout=aiohttp.ClientTimeout(total=2)) as r:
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
            async with s.get(f_url, timeout=aiohttp.ClientTimeout(total=2)) as r:
                if r.status != 200:
                    return False
                h = (await r.text()).lower()
                if "tm-status-avail" in h or "tm-status-taken" in h or "place a bid" in h or "buy now" in h:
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
    return Kb(inline_keyboard=rows)

@dp.message(Command("stats"))
async def cmd_stats(m: types.Message):
    if m.from_user.id in ADMIN_IDS:
        await m.answer(f"📊 Всего: **{len(known_users)}** | VIP: **{len(vip_users)}** | Оплат: **{len(paid_users)}**", parse_mode="Markdown")

@dp.message(CommandStart())
async def cmd_start(m: types.Message):
    uid, args = m.from_user.id, m.text.split(maxsplit=1)
    if uid not in known_users:
        known_users.add(uid)
        if len(args) > 1 and args[1].isdigit() and int(args[1]) != uid:
            s = referrals.setdefault(int(args[1]), set())
            s.add(uid)
            if len(s) >= REF_GOAL and int(args[1]) not in vip_users:
                vip_users.add(int(args[1]))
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
    else:
        await c.message.edit_text("💎 **NickRadar** — поиск свободных юзернеймов!\n\nВыберите действие:", parse_mode="Markdown", reply_markup=menu(c.from_user.id in vip_users))
    await c.answer()

@dp.pre_checkout_query()
async def pre_q(q: types.PreCheckoutQuery):
    await q.answer(ok=True)

@dp.message(F.successful_payment)
async def ok_pay(m: types.Message):
    vip_users.add(m.from_user.id)
    paid_users.add(m.from_user.id)
    await m.answer("🎉 **VIP активирован!** Теперь доступны сильная проверка и редкие юзернеймы.", parse_mode="Markdown", reply_markup=menu(True))

@dp.callback_query(F.data.in_({"find_free", "find_vip", "find_vip_strict", "find_rare"}))
async def cb_search(c: types.CallbackQuery):
    if c.data != "find_free" and c.from_user.id not in vip_users:
        return await c.answer("❌ Нет VIP!", show_alert=True)
    if (w := check_cd(c.from_user.id)) > 0:
        return await c.answer(f"⏳ Подождите {w} сек.!", show_alert=True)

    await c.answer()
    is_free = c.data == "find_free"
    is_rare = c.data == "find_rare"
    strict = c.data in ("find_vip_strict", "find_rare")

    if is_rare:
        status_text = "💎 Ищу редкие 5-буквенные юзернеймы..."
    elif strict:
        status_text = "🛡️ Идет сильная проверка 5-букв (без аукциона)..."
    elif not is_free:
        status_text = "⚡ Идет обычная проверка 5-букв..."
    else:
        status_text = "🔍 Сканирую базу (6-7 букв)..."

    await c.message.edit_text(status_text)
    nicks = await find_nicks(random.choice([6, 7]) if is_free else 5, strict=strict, rare=is_rare)

    if not nicks:
        return await c.message.edit_text("😔 Ничего не нашлось, нажмите еще раз!", reply_markup=menu(c.from_user.id in vip_users))

    header = "💎 **Редкие 5-буквенные ники (нажми чтобы скопировать):**" if is_rare else "✨ **Свободные ники (нажми чтобы скопировать):**"
    await c.message.edit_text(
        f"{header}\n\n" + "\n".join(f"• `{n}`" for n in nicks),
        parse_mode="Markdown",
        reply_markup=menu(c.from_user.id in vip_users)
    )

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
