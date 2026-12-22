import asyncio, logging, os, random, time, aiohttp
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SPONSORS = []
S, BT, DM, AT = chr(47), chr(96), chr(128142), chr(64)
WEBAPP_URL = f"https:{S}{S}sisikovanatala-cmyk.github.io{S}index.html{S}"
REF_GOAL, COOLDOWN, ADMIN_IDS = 3, 10, {7308049934}

logging.basicConfig(level=logging.INFO)
bot, dp = Bot(token=BOT_TOKEN), Dispatcher()
vip_users, known_users = {7308049934}, {7308049934}
paid_users, referrals, last_search = set(), {}, {}

CLEAN = list("bdfghklmnprstv")
ALL = list("bdfghklmnprstvwyz")
VOWS = list("aeiou")

def make_word(length: int) -> str:
    if length == 5:
        r = random.random()
        if r < 0.25:
            c1, v1, c2 = random.choice(ALL), random.choice(VOWS), random.choice(ALL)
            return f"{c1}{v1}{c2}{v1}{c1}"
        w = [random.choice(CLEAN if i % 2 == 0 else VOWS) for i in range(5)]
        if r < 0.70:
            w[random.choice([0, 2, 4])] = random.choice(["w", "y", "z"])
        return "".join(w)
    b = "".join(random.choice(CLEAN if i % 2 == 0 else VOWS) for i in range(length))
    if random.random() < 0.75:
        p = random.randint(2, length - 2)
        b = b[:p] + "_" + b[p + 1 :]
    return b

async def is_nick_free(session: aiohttp.ClientSession, nick: str) -> bool:
    try:
        async with session.get(f"https:{S}{S}t.me{S}{nick}", timeout=aiohttp.ClientTimeout(total=4)) as r:
            if r.status != 200:
                return False
            h = (await r.text()).lower()
            if "tgme_page_title" in h or "tgme_page_extra" in h or "you can contact" not in h:
                return False
        async with session.get(f"https:{S}{S}fragment.com{S}username{S}{nick}", timeout=aiohttp.ClientTimeout(total=4)) as fr:
            if fr.status != 200:
                return False
            fh = (await fr.text()).lower()
            return "unavailable" in fh and not any(x in fh for x in ("on auction", "for sale", "sold", "place a bid", "buy now"))
    except Exception:
        return False

async def find_free_nicks(length: int, count: int = 4) -> list[str]:
    found = []
    async with aiohttp.ClientSession(headers={"User-Agent": "Mozilla/5.0"}) as session:
        for _ in range(40):
            cands = list({make_word(length) for _ in range(15)})
            res = await asyncio.gather(*(is_nick_free(session, c) for c in cands))
            for c, ok in zip(cands, res):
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
    vb = InlineKeyboardButton(text=f"{DM} VIP: Найти 5-букв (Активно)", callback_data="find_vip") if vip else InlineKeyboardButton(text=f"{DM} VIP: Найти 5-букв (15 ⭐)", callback_data="buy_vip")
    rows = [[InlineKeyboardButton(text="🔍 Найти свободный ник (6-7 букв)", callback_data="find_free")], [vb]]
    if not vip:
        rows.append([InlineKeyboardButton(text=f"🎁 Пригласить {REF_GOAL} друзей (VIP бесплатно)", callback_data="ref_info")])
    rows.append([InlineKeyboardButton(text="🌐 Открыть сканер NickRadar", web_app=types.WebAppInfo(url=f"{WEBAPP_URL}?vip=1" if vip else WEBAPP_URL))])
    return InlineKeyboardMarkup(inline_keyboard=rows)

@dp.message(Command("stats"))
async def cmd_stats(m: types.Message):
    if m.from_user.id in ADMIN_IDS:
        await m.answer(f"📊 **Статистика:**\n👥 Всего: **{len(known_users)}**\n{DM} VIP: **{len(vip_users)}**\n⭐ Оплат: **{len(paid_users)}**\n🤝 Рефералов: **{sum(len(v) for v in referrals.values())}**", parse_mode="Markdown")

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
                try: await bot.send_message(inv, f"🎉 **{REF_GOAL} друзей!** VIP активирован!", parse_mode="Markdown")
                except Exception: pass
    if not await check_subs(uid):
        kb = [[InlineKeyboardButton(text=sp["title"], url=sp["url"])] for sp in SPONSORS] + [[InlineKeyboardButton(text="✅ Проверить", callback_data="check_sub")]]
        return await m.answer("📢 Подпишитесь на спонсоров:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await m.answer("👋 **NickRadar** — поиск свободных юзернеймов!\n\nВыберите действие:", parse_mode="Markdown", reply_markup=menu(uid in vip_users))

@dp.callback_query(F.data == "ref_info")
async def cb_ref(c: types.CallbackQuery):
    uid, me = c.from_user.id, await bot.get_me()
    await c.message.edit_text(f"🎁 **VIP за друзей!**\nСсылка:\n{BT}https:{S}{S}t.me{S}{me.username}?start={uid}{BT}\nПриглашено: **{len(referrals.get(uid, set()))}/{REF_GOAL}**", parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="back_main")]]))

@dp.callback_query(F.data == "back_main")
async def cb_back(c: types.CallbackQuery):
    await c.message.edit_text("👋 **NickRadar** — поиск свободных юзернеймов!\n\nВыберите действие:", parse_mode="Markdown", reply_markup=menu(c.from_user.id in vip_users))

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
    nicks = await find_free_nicks(random.choice([6, 7]), 4)
    if not nicks:
        return await c.message.edit_text("😔 Не нашлось, нажмите ещё раз!", reply_markup=menu(c.from_user.id in vip_users))
    await c.message.edit_text("✨ **Свободные ники:**\n\n" + "\n".join(f"- {BT}{AT}{n}{BT}" for n in nicks), parse_mode="Markdown", reply_markup=menu(c.from_user.id in vip_users))

@dp.callback_query(F.data == "buy_vip")
async def cb_buy(c: types.CallbackQuery):
    await c.message.answer_invoice(title=f"{DM} VIP NickRadar", description="Поиск 5-буквенных ников", payload="vip_access", currency="XTR", prices=[LabeledPrice(label="VIP", amount=15)])
    await c.answer()

@dp.pre_checkout_query()
async def pre_q(q: types.PreCheckoutQuery):
    await q.answer(ok=True)

@dp.message(F.successful_payment)
async def ok_pay(m: types.Message):
    vip_users.add(m.from_user.id)
    paid_users.add(m.from_user.id)
    await m.answer("🎉 **VIP активирован!**", parse_mode="Markdown", reply_markup=menu(True))

@dp.callback_query(F.data == "find_vip")
async def cb_vip(c: types.CallbackQuery):
    if c.from_user.id not in vip_users:
        return await c.answer("❌ Нет VIP!", show_alert=True)
    if (w := check_cd(c.from_user.id)) > 0:
        return await c.answer(f"⏳ Подождите {w} сек.!", show_alert=True)
    await c.message.edit_text(f"{DM} Ищу 5-буквенные ники (без аукциона)...")
    nicks = await find_free_nicks(5, 5)
    if not nicks:
        return await c.message.edit_text("😔 Сейчас нет свободных, нажмите ещё раз!", reply_markup=menu(True))
    await c.message.edit_text(f"{DM} **Свободные 5-буквенные:**\n\n" + "\n".join(f"- {BT}{AT}{n}{BT}" for n in nicks), parse_mode="Markdown", reply_markup=menu(True))

async def main():
    await dp.start_polling(bot)

asyncio.run(main())
