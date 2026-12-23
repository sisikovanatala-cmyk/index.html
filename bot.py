async def find_nicks(length: int, strict: bool = False) -> list:
    found = list()
    attempts, batch, target = (20, 6, 4) if strict else (12, 8, 4)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9"
    }
    async with aiohttp.ClientSession(headers=headers) as s:
        for _ in range(attempts):
            cands = list({make_word(length) for _ in range(batch)})
            res = await asyncio.gather(*(chk_nick(s, c, strict=strict) for c in cands))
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
    if (p := time.time() - last_search.get(uid, 0)) < COOLDOWN:
        return int(COOLDOWN - p) + 1
    last_search[uid] = time.time()
    return 0

def menu(vip: bool = False) -> Kb:
    rows = [[Btn(text="🆓 Найти ник (6-7 букв)", callback_data="find_free")]]
    if vip:
        rows.append([Btn(text="⚡ Быстрый поиск 5-букв", callback_data="find_vip")])
        rows.append([Btn(text="🛡️ Точный поиск 5-букв (100% свободные)", callback_data="find_vip_strict")])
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
                checks = await asyncio.gather(*(has_valid_gift(r) for r in s))
                valid = {r for r, ok in zip(s, checks) if ok}
                if len(valid) >= REF_GOAL:
                    vip_users.add(inv)
                    save_data()
                    try:
                        await bot.send_message(inv, "🎉 **Поздравляем!** Все 3 друга прошли проверку — **VIP активирован!**", parse_mode="Markdown")
                    except Exception:
                        pass
                else:
                    referrals[inv] = valid
                    save_data()
                    try:
                        await bot.send_message(inv, f"❌ **Проверка 3/3 не пройдена!**\n\nБез подарка: **{len(s) - len(valid)}** из 3 (нужен открытый подарок от Мишки за 15 ⭐ до Пепе).\nТекущий прогресс: **{len(valid)}/{REF_GOAL}**.", parse_mode="Markdown")
                    except Exception:
                        pass
    await m.answer("💎 **NickRadar** — поиск свободных юзернеймов!\n\nВыберите действие:", parse_mode="Markdown", reply_markup=menu(uid in vip_users))

@dp.callback_query(F.data.in_({"ref_info", "back_main", "buy_vip"}))
async def cb_nav(c: types.CallbackQuery):
    if c.data == "buy_vip":
        await c.message.answer_invoice(title="👑 VIP NickRadar", description="Поиск свободных 5-буквенных юзернеймов", payload="vip", currency="XTR", prices=[LabeledPrice(label="VIP доступ", amount=50)])
    elif c.data == "ref_info":
        me = await bot.get_me()
        cnt = len(referrals.get(c.from_user.id, set()))
        link = f"https:{SEP}{SEP}t.me{SEP}{me.username}?start={c.from_user.id}"
        kb = Kb(inline_keyboard=[[Btn(text="🔙 Назад", callback_data="back_main")]])
        await c.message.edit_text(f"🎁 **Бесплатный VIP за друзей**\n\nПригласи **{REF_GOAL} друзей** по ссылке, и VIP откроется навсегда!\n\n🛡️ **Защита от накрутки:** после набора 3/3 бот проверит всех — у каждого должен быть открытый подарок (от Мишки за 15 ⭐ до Пепе).\n\n📊 Прогресс: **{cnt}/{REF_GOAL}**\n🔗 Ссылка (нажми чтобы скопировать):\n`{link}`", parse_mode="Markdown", reply_markup=kb)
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
    save_data()
    await m.answer("🎉 **VIP активирован!** Теперь доступен поиск 5-буквенных ников.", parse_mode="Markdown", reply_markup=menu(True))

@dp.callback_query(F.data.in_({"find_free", "find_vip", "find_vip_strict"}))
async def cb_search(c: types.CallbackQuery):
    if c.data != "find_free" and c.from_user.id not in vip_users:
        return await c.answer("❌ Нет VIP!", show_alert=True)
    if (w := check_cd(c.from_user.id)) > 0:
        return await c.answer(f"⏳ Подождите {w} сек.!", show_alert=True)
    await c.answer()
    is_free = c.data == "find_free"
    strict = c.data == "find_vip_strict"
    status = "🛡️ Ищу 100% свободные 5-буквенные ники (проверка Fragment)..." if strict else ("⚡ Идет быстрый поиск 5-букв..." if not is_free else "🔍 Сканирую базу (6-7 букв)...")
    await c.message.edit_text(status)
    nicks = await find_nicks(random.choice((6, 7)) if is_free else 5, strict=strict)
    if not nicks:
        return await c.message.edit_text("😔 Ничего не нашлось, нажмите еще раз!", reply_markup=menu(c.from_user.id in vip_users))
    await c.message.edit_text("✨ **Свободные ники (нажми чтобы скопировать):**\n\n" + "\n".join(f"• `{n}`" for n in nicks), parse_mode="Markdown", reply_markup=menu(c.from_user.id in vip_users))

async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())

