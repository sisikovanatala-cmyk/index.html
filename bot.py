import asyncio, logging, os, random, time, aiohttp
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SPONSORS = []
S = chr(47)
BT = chr(96)
WEBAPP_URL = f"https:{S}{S}sisikovanatala-cmyk.github.io{S}index.html{S}"
REF_GOAL, COOLDOWN, ADMIN_IDS = 3, 10, {7308049934}

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

vip_users = {7308049934}
known_users = {7308049934}
paid_users: set[int] = set()
referrals: dict[int, set[int]] = {}
last_search: dict[int, float] = {}

CLEAN_CONS = list("bdfghklmnprstv")
ALL_CONS = list("bdfghklmnprstvwyz")
VOWS = list("aeiou")

def make_word(length: int) -> str:
    if length == 5:
        mode = random.random()
        if mode < 0.25:
            c1, v1, c2 = random.choice(ALL_CONS), random.choice(VOWS), random.choice(ALL_CONS)
            return f"{c1}{v1}{c2}{v1}{c1}"
        elif mode < 0.70:
            word = [random.choice(CLEAN_CONS if i % 2 == 0 else VOWS) for i in range(5)]
            pos = random.choice([0, 2, 4])
            word[pos] = random.choice(["w", "y", "z"])
            return "".join(word)
        else:
            return "".join(random.choice(CLEAN_CONS if i % 2 == 0 else VOWS) for i in range(5))
    base = "".join(random.choice(CLEAN_CONS if i % 2 == 0 else VOWS) for i in range(length))
    if random.random() < 0.75:
        pos = random.randint(2, length - 2)
        base = base[:pos] + "_" + base[pos + 1 :]
    return base

async def is_nick_free(session: aiohttp.ClientSession, nick: str) -> bool:
    tg_url = f"https:{S}{S}t.me{S}{nick}"
    frag_url = f"https:{S}{S}fragment.com{S}username{S}{nick}"
    try:
        async with session.get(tg_url, timeout=aiohttp.ClientTimeout(total=4)) as resp:
            if resp.status != 200:
                return False
            html = await resp.text()
            if "tgme_page_title" in html or "tgme_page_extra" in html:
                return False
            if "you can contact" not in html.lower():
                return False

        async with session.get(frag_url, timeout=aiohttp.ClientTimeout(total=4)) as fresp:
            if fresp.status != 200:
                return False
            fhtml = (await fresp.text()).lower()
            if "unavailable" not in fhtml:
                return False
            if any(w in fhtml for w in ("on auction", "for sale", "sold", "place a bid", "buy now")):
                return False
            return True
    except Exception:
        return False

async def find_free_nicks(length: int, count: int = 4) -> list[str]:
    found = []
    headers = {"User-Agent": "Mozilla/5.0"}
    async with aiohttp.ClientSession(headers=headers) as session:
        for _ in range(40):
            candidates = list({make_word(length) for _ in range(15)})
            results = await asyncio.gather(*(is_nick_free(session, c) for c in candidates))
            for cand, ok in zip(candidates, results):
                if ok and cand not in found:
                    found.append(cand)
                    if len(found) >= count:
                        return found
    return found

async def check_subs(user_id: int) -> bool:
    for sp in SPONSORS:
        try:
            m = await bot.get_chat_member(sp["username"], user_id)
            if m.status in ("left", "kicked"):
                return False
        except Exception:
            continue
    return True

def check_cooldown(user_id: int) -> int:
    if user_id in ADMIN_IDS:
        return 0
    now = time.time()
    passed = now - last_search.get(user_id, 0)
    if passed < COOLDOWN:
        return int(COOLDOWN - passed) + 1
    last_search[user_id] = now
    return 0

def main_menu(is_vip: bool = False) -> InlineKeyboardMarkup:
    vip_btn = InlineKeyboardButton(text="💎 VIP: Найти 5-букв (Активно)", callback_data="find_vip") if is_vip else InlineKeyboardButton(text="💎 VIP: Найти 5-букв (15 ⭐)", callback_data="buy_vip")
    app_url = f"{WEBAPP_URL}?vip=1" if is_vip else WEBAPP_URL
    rows = [[InlineKeyboardButton(text="🔍 Найти свободный ник (6-7 букв)", callback_data="find_free")], [vip_btn]]
    if not is_vip:
        rows.append([InlineKeyboardButton(text=f"🎁 Пригласить {REF_GOAL} друзей (VIP бесплатно)", callback_data="ref_info")])
    rows.append([InlineKeyboardButton(text="🌐 Открыть сканер NickRadar", web_app=types.WebAppInfo(url=app_url))])
    return InlineKeyboardMarkup(inline_keyboard=rows)

@dp.message(Command("stats"))
async def cmd_stats(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return
    total_refs = sum(len(v) for v in referrals.values())
    await message.answer(f"📊 **Статистика NickRadar:**\n\n👥 Всего запустили бота: **{len(known_users)}**\n💎 С VIP: **{len(vip_users)}**\n⭐ Купили за звезды: **{len(paid_users)}**\n🤝 По рефералке: **{total_refs}**", parse_mode="Markdown")

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    uid = message.from_user.id
    args = message.text.split(maxsplit=1)
    if uid not in known_users:
        known_users.add(uid)
        if len(args) > 1 and args[1].isdigit() and int(args[1]) != uid:
            inv = int(args[1])
            s = referrals.setdefault(inv, set())
            s.add(uid)
            if len(s) >= REF_GOAL and inv not in vip_users:
                vip_users.add(inv)
                try:
                    await bot.send_message(inv, f"🎉 **{REF_GOAL} друзей запустили бота!** VIP активирован бесплатно!", parse_mode="Markdown")
                except Exception:
                    pass
            elif inv not in vip_users:
                try:
                    await bot.send_message(inv, f"👤 Друг запустил бота! Прогресс: **{len(s)} из {REF_GOAL}**.", parse_mode="Markdown")
                except Exception:
                    pass
    if not await check_subs(uid):
        kb = [[InlineKeyboardButton(text=sp["title"], url=sp["url"])] for sp in SPONSORS] + [[InlineKeyboardButton(text="✅ Проверить подписку", callback_data="check_sub")]]
        await message.answer("📢 Подпишитесь на каналы спонсоров:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
        return
    await message.answer("👋 **NickRadar** — поиск свободных юзернеймов в Telegram!\n\nВыберите действие ниже:", parse_mode="Markdown", reply_markup=main_menu(uid in vip_users))

@dp.callback_query(F.data == "ref_info")
async def cb_ref_info(call: types.CallbackQuery):
    uid = call.from_user.id
    me = await bot.get_me()
    link = f"https:{S}{S}t.me{S}{me.username}?start={uid}"
    cnt = len(referrals.get(uid, set()))
    await call.message.edit_text(f"🎁 **VIP бесплатно за друзей!**\n\nПригласи **{REF_GOAL} друзей** по ссылке:\n{BT}{link}{BT}\n\nПриглашено: **{cnt} из {REF_GOAL}**", parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="back_main")]]))

@dp.callback_query(F.data == "back_main")
async def cb_back_main(call: types.CallbackQuery):
    await call.message.edit_text("👋 **NickRadar** — поиск свободных юзернеймов в Telegram!\n\nВыберите действие ниже:", parse_mode="Markdown", reply_markup=main_menu(call.from_user.id in vip_users))

@dp.callback_query(F.data == "check_sub")
async def cb_check_sub(call: types.CallbackQuery):
    if await check_subs(call.from_user.id):
        await call.message.edit_text("✅ Подписка подтверждена!", reply_markup=main_menu(call.from_user.id in vip_users))
    else:
        await call.answer("❌ Вы подписались не на все каналы!", show_alert=True)

@dp.callback_query(F.data == "find_free")
async def cb_find_free(call: types.CallbackQuery):
    w = check_cooldown(call.from_user.id)
    if w > 0:
        await call.answer(f"⏳ Подождите {w} сек.!", show_alert=True)
        return
    await call.message.edit_text("🔍 Сканирую базу Telegram (6-7 символов)...")
    nicks = await find_free_nicks(random.choice([6, 7]), count=4)
    if not nicks:
        await call.message.edit_text("😔 Ничего не нашлось, попробуйте нажать ещё раз!", reply_markup=main_menu(call.from_user.id in vip_users))
        return
    txt = "✨ **Найдены свободные ники:**\n\n" + "\n".join(f"• {BT}@{n}{BT}" for n in nicks) + "\n\nНажмите на ник, чтобы скопировать."
    await call.message.edit_text(txt, parse_mode="Markdown", reply_markup=main_menu(call.from_user.id in vip_users))

@dp.callback_query(F.data == "buy_vip")
async def cb_buy_vip(call: types.CallbackQuery):
    await call.message.answer_invoice(title="💎 VIP доступ NickRadar", description="Поиск коротких 5-буквенных юзернеймов", payload="vip_access", currency="XTR", prices=[LabeledPrice(label="VIP доступ", amount=15)])
    await call.answer()

@dp.pre_checkout_query()
async def pre_checkout_query(q: types.PreCheckoutQuery):
    await q.answer(ok=True)

@dp.message(F.successful_payment)
async def success_payment(msg: types.Message):
    vip_users.add(msg.from_user.id)
    paid_users.add(msg.from_user.id)
    await msg.answer("🎉 **Оплата прошла успешно!** VIP активирован ✨", parse_mode="Markdown", reply_markup=main_menu(True))

@dp.callback_query(F.data == "find_vip")
async def cb_find_vip(call: types.CallbackQuery):
    if call.from_user.id not in vip_users:
        await call.answer("❌ У вас нет VIP-доступа!", show_alert=True)
        return
    w = check_cooldown(call.from_user.id)
    if w > 0:
        await call.answer(f"⏳ Подождите {w} сек.!", show_alert=True)
        return
    await call.message.edit_text("💎 Сканирую редкие 5-буквенные ники (отсеиваю аукцион)...")
    nicks = await find_free_nicks(5, count=5)
    if not nicks:
        await call.message.edit_text("😔 Сейчас свободных 5-буквенных не попалось, нажмите поиск ещё раз!", reply_markup=main_menu(True))
        return
