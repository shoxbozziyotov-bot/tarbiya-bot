import asyncio, logging, sqlite3, openpyxl
from datetime import datetime
from aiogram import Bot, Dispatcher, Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton, FSInputFile
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

BOT_TOKEN = '9228648490:AAGD_57lAdzhRrBewAKjMEokMeZg44H9s1Y'
ADMIN_ID = 5936276531

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
admin_router = Router()

conn = sqlite3.connect('school_bot.db', check_same_thread=False)
cur = conn.cursor()
cur.execute('CREATE TABLE IF NOT EXISTS users (tg_id INTEGER PRIMARY KEY, full_name TEXT, grade INTEGER, school TEXT, status TEXT, reg_date TEXT)')
cur.execute('CREATE TABLE IF NOT EXISTS topics (id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT, grade INTEGER, title TEXT, theory_text TEXT, pdf_file_id TEXT, time_per_question INTEGER)')
cur.execute('CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, topic_id INTEGER, q_type TEXT, question_text TEXT, opt_a TEXT, opt_b TEXT, opt_c TEXT, opt_d TEXT, correct_opt TEXT)')
cur.execute('CREATE TABLE IF NOT EXISTS results (id INTEGER PRIMARY KEY AUTOINCREMENT, tg_id INTEGER, topic_id INTEGER, score INTEGER, total_questions INTEGER, percentage REAL, date_taken TEXT)')
conn.commit()

class ASt(StatesGroup):
    sub, gr, title, theory, pdf, time, q_top, q_type, q_txt, q_opt, q_ans, bc_t, bc_m = [State() for _ in range(13)]

class USt(StatesGroup):
    name, gr, sch, test = [State() for _ in range(4)]

def admin_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text='➕ Yangi mavzu'), KeyboardButton(text='❓ Test qo\'shish')],[KeyboardButton(text='📊 Reyting'), KeyboardButton(text='📥 Excel yuklash')],[KeyboardButton(text='📢 Xabar yuborish'), KeyboardButton(text='🗑 Mavzuni o\'chirish')]], resize_keyboard=True)

def user_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text='📚 Tarbiya'), KeyboardButton(text='⚖️ Huquq')],[KeyboardButton(text='📊 Natijalarim')]], resize_keyboard=True)
@admin_router.callback_query(F.data.startswith('app_'))
async def app_u(c: CallbackQuery):
    if c.from_user.id != ADMIN_ID: return
    uid = int(c.data.split('_')[1])
    cur.execute('UPDATE users SET status="approved" WHERE tg_id=?', (uid,))
    conn.commit()
    await c.message.edit_text(c.message.text + '\n\n✅ TASDIQLANDI!')
    try: await bot.send_message(uid, '🎉 Arizangiz tasdiqlandi! /start bosing.', protect_content=True)
    except: pass

@admin_router.callback_query(F.data.startswith('rej_'))
async def rej_u(c: CallbackQuery):
    if c.from_user.id != ADMIN_ID: return
    uid = int(c.data.split('_')[1])
    cur.execute('UPDATE users SET status="blocked" WHERE tg_id=?', (uid,))
    conn.commit()
    await c.message.edit_text(c.message.text + '\n\n❌ RAD ETILDI!')

@admin_router.message(F.text == '➕ Yangi mavzu')
async def add_t1(m: Message, state: FSMContext):
    if m.from_user.id != ADMIN_ID: return
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='Tarbiya', callback_data='as_Tarbiya'), InlineKeyboardButton(text='Huquq', callback_data='as_Huquq')]])
    await m.answer('Fanni tanlang:', reply_markup=kb)
    await state.set_state(ASt.sub)

@admin_router.callback_query(ASt.sub, F.data.startswith('as_'))
async def add_t2(c: CallbackQuery, state: FSMContext):
    await state.update_data(sub=c.data.split('_')[1])
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f'{g}-sinf', callback_data=f'ag_{g}') for g in range(5,9)], [InlineKeyboardButton(text=f'{g}-sinf', callback_data=f'ag_{g}') for g in range(9,12)]])
    await c.message.edit_text('Sinfni tanlang:', reply_markup=kb)
    await state.set_state(ASt.gr)

@admin_router.callback_query(ASt.gr, F.data.startswith('ag_'))
async def add_t3(c: CallbackQuery, state: FSMContext):
    await state.update_data(gr=int(c.data.split('_')[1]))
    await c.message.edit_text('Mavzu nomini yozing:')
    await state.set_state(ASt.title)

@admin_router.message(ASt.title)
async def add_t4(m: Message, state: FSMContext):
    await state.update_data(title=m.text)
    await m.answer('Nazariy matnni yuboring (bo\'lmasa - yozing):')
    await state.set_state(ASt.theory)

@admin_router.message(ASt.theory)
async def add_t5(m: Message, state: FSMContext):
    await state.update_data(theory='' if m.text=='-' else m.text)
    await m.answer('PDF fayl yuboring (bo\'lmasa - yozing):')
    await state.set_state(ASt.pdf)

@admin_router.message(ASt.pdf)
async def add_t6(m: Message, state: FSMContext):
    pid = m.document.file_id if m.document else ''
    await state.update_data(pdf=pid)
    await m.answer('Har bir savol uchun necha soniya berilsin? (Masalan: 30):')
    await state.set_state(ASt.time)

@admin_router.message(ASt.time)
async def add_t7(m: Message, state: FSMContext):
    if not m.text.isdigit(): return await m.answer('Faqat raqam yozing:')
    d = await state.get_data()
    cur.execute('INSERT INTO topics (subject,grade,title,theory_text,pdf_file_id,time_per_question) VALUES (?,?,?,?,?,?)', (d['sub'], d['gr'], d['title'], d['theory'], d['pdf'], int(m.text)))
    conn.commit()
    await state.clear()
    await m.answer('✅ Mavzu saqlandi!', reply_markup=admin_kb())
@admin_router.message(F.text == '❓ Test qo\'shish')
async def add_q1(m: Message, state: FSMContext):
    if m.from_user.id != ADMIN_ID: return
    cur.execute('SELECT id, subject, grade, title FROM topics ORDER BY id DESC LIMIT 15')
    ts = cur.fetchall()
    if not ts: return await m.answer('Avval mavzu qo\'shing!')
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f'{t[2]}-sinf | {t[1]} | {t[3][:20]}', callback_data=f'qt_{t[0]}')] for t in ts])
    await m.answer('Mavzuni tanlang:', reply_markup=kb)
    await state.set_state(ASt.q_top)

@admin_router.callback_query(ASt.q_top, F.data.startswith('qt_'))
async def add_q2(c: CallbackQuery, state: FSMContext):
    await state.update_data(tid=int(c.data.split('_')[1]))
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='4 variantli (A,B,C,D)', callback_data='qy_4'), InlineKeyboardButton(text='Ha / Yo\'q', callback_data='qy_yn')]])
    await c.message.edit_text('Savol turini tanlang:', reply_markup=kb)
    await state.set_state(ASt.q_type)

@admin_router.callback_query(ASt.q_type, F.data.startswith('qy_'))
async def add_q3(c: CallbackQuery, state: FSMContext):
    await state.update_data(qt=c.data.split('_')[1])
    await c.message.edit_text('Savol matnini yozing:')
    await state.set_state(ASt.q_txt)

@admin_router.message(ASt.q_txt)
async def add_q4(m: Message, state: FSMContext):
    await state.update_data(txt=m.text)
    d = await state.get_data()
    if d['qt'] == 'yn':
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='Ha', callback_data='qa_Ha'), InlineKeyboardButton(text='Yo\'q', callback_data='qa_Yo\'q')]])
        await m.answer('To\'g\'ri javobni tanlang:', reply_markup=kb)
        await state.set_state(ASt.q_ans)
    else:
        await m.answer('4 ta variantni 4 qatorda yozing:\nA variant\nB variant\nC variant\nD variant')
        await state.set_state(ASt.q_opt)

@admin_router.message(ASt.q_opt)
async def add_q5(m: Message, state: FSMContext):
    ls = [x.strip() for x in m.text.split('\n') if x.strip()]
    if len(ls) != 4: return await m.answer('4 ta qatorda yozing!')
    await state.update_data(opts=ls)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=x, callback_data=f'qa_{x}') for x in ['A','B','C','D']]])
    await m.answer('To\'g\'ri javob harfini tanlang:', reply_markup=kb)
    await state.set_state(ASt.q_ans)

@admin_router.callback_query(ASt.q_ans, F.data.startswith('qa_'))
async def add_q6(c: CallbackQuery, state: FSMContext):
    ans = c.data.split('_')[1]
    d = await state.get_data()
    o = d.get('opts', ['Ha','Yo\'q','',''])
    cur.execute('INSERT INTO questions (topic_id,q_type,question_text,opt_a,opt_b,opt_c,opt_d,correct_opt) VALUES (?,?,?,?,?,?,?,?)', (d['tid'], d['qt'], d['txt'], o[0], o[1], o[2], o[3], ans))
    conn.commit()
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='➕ Yana savol', callback_data=f'qt_{d["tid"]}')], [InlineKeyboardButton(text='🏠 Menyu', callback_data='ahome')]])
    await c.message.edit_text('✅ Savol saqlandi!', reply_markup=kb)
    await state.set_state(ASt.q_top)

@admin_router.callback_query(F.data == 'ahome')
async def ahome(c: CallbackQuery, state: FSMContext):
    await state.clear()
    await c.message.delete()
    await c.message.answer('Admin menyu:', reply_markup=admin_kb())
@admin_router.message(F.text == '📊 Reyting')
async def stat_m(m: Message):
    if m.from_user.id != ADMIN_ID: return
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='🏆 Umumiy TOP-25', callback_data='st_all')], [InlineKeyboardButton(text='📚 Tarbiya', callback_data='st_s_Tarbiya'), InlineKeyboardButton(text='⚖️ Huquq', callback_data='st_s_Huquq')], [InlineKeyboardButton(text=f'{g}-sinf', callback_data=f'st_g_{g}') for g in range(5,9)], [InlineKeyboardButton(text=f'{g}-sinf', callback_data=f'st_g_{g}') for g in range(9,12)]])
    await m.answer('O\'zlashtirish darajasini tanlang:', reply_markup=kb)

@admin_router.callback_query(F.data.startswith('st_'))
async def stat_show(c: CallbackQuery):
    p = c.data.split('_')
    q = 'SELECT u.full_name, u.grade, u.school, t.subject, t.title, r.score, r.total_questions, r.percentage FROM results r JOIN users u ON r.tg_id=u.tg_id JOIN topics t ON r.topic_id=t.id '
    if p[1] == 'all': cur.execute(q + 'ORDER BY r.percentage DESC LIMIT 25'); ttl = '🏆 UMUMIY REYTING'
    elif p[1] == 's': cur.execute(q + 'WHERE t.subject=? ORDER BY r.percentage DESC LIMIT 25', (p[2],)); ttl = f'📚 {p[2].upper()} REYTINGI'
    else: cur.execute(q + 'WHERE u.grade=? ORDER BY r.percentage DESC LIMIT 25', (int(p[2]),)); ttl = f'🎓 {p[2]}-SINF REYTINGI'
    rs = cur.fetchall()
    if not rs: return await c.answer('Hozircha natijalar yo\'q!', show_alert=True)
    txt = f'{ttl}:\n\n' + '\n'.join([f'{i}. {r[0]} ({r[1]}-sinf, {r[2]}) | {r[3]} ({r[4]}): {r[5]}/{r[6]} ({r[7]}%)' for i,r in enumerate(rs,1)])
    await c.message.edit_text(txt[:4000])

@admin_router.message(F.text == '📥 Excel yuklash')
async def export_xl(m: Message):
    if m.from_user.id != ADMIN_ID: return
    cur.execute('SELECT u.full_name, u.grade, u.school, t.subject, t.title, r.score, r.total_questions, r.percentage, r.date_taken FROM results r JOIN users u ON r.tg_id=u.tg_id JOIN topics t ON r.topic_id=t.id ORDER BY u.grade, r.percentage DESC')
    rs = cur.fetchall()
    if not rs: return await m.answer('Excel uchun hali natijalar yo\'q!')
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Natijalar'
    ws.append(['№', 'O\'quvchi F.I.Sh', 'Sinf', 'Maktab', 'Fan', 'Mavzu', 'To\'g\'ri javob', 'Jami savol', 'Foiz (%)', 'Sana'])
    for i, r in enumerate(rs, 1): ws.append([i, r[0], f'{r[1]}-sinf', r[2], r[3], r[4], r[5], r[6], r[7], r[8]])
    fn = f'Natijalar_{datetime.now().strftime("%Y%m%d_%H%M")}.xlsx'
    wb.save(fn)
    await m.answer_document(FSInputFile(fn), caption='📊 Barcha o\'quvchilarning o\'zlashtirish jadvali (Excel)')

@admin_router.message(F.text == '📢 Xabar yuborish')
async def bc1(m: Message, state: FSMContext):
    if m.from_user.id != ADMIN_ID: return
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='👥 Barcha o\'quvchilarga', callback_data='bc_all')], [InlineKeyboardButton(text=f'{g}-sinf', callback_data=f'bc_{g}') for g in range(5,9)], [InlineKeyboardButton(text=f'{g}-sinf', callback_data=f'bc_{g}') for g in range(9,12)]])
    await m.answer('Kimga xabar yubormoqchisiz?', reply_markup=kb)
    await state.set_state(ASt.bc_t)

@admin_router.callback_query(ASt.bc_t, F.data.startswith('bc_'))
async def bc2(c: CallbackQuery, state: FSMContext):
    await state.update_data(t=c.data.split('_')[1])
    await c.message.edit_text('Yuboriladigan xabar matnini (yoki rasm/fayl) yuboring:')
    await state.set_state(ASt.bc_m)

@admin_router.message(ASt.bc_m)
async def bc3(m: Message, state: FSMContext):
    d = await state.get_data()
    if d['t'] == 'all': cur.execute('SELECT tg_id FROM users WHERE status="approved"')
    else: cur.execute('SELECT tg_id FROM users WHERE status="approved" AND grade=?', (int(d['t']),))
    cnt = 0
    for (u,) in cur.fetchall():
        try: await m.copy_to(u, protect_content=True); cnt += 1
        except: pass
    await state.clear()
    await m.answer(f'✅ Xabar {cnt} ta o\'quvchiga yuborildi!', reply_markup=admin_kb())

@admin_router.message(F.text == '🗑 Mavzuni o\'chirish')
async def del_t1(m: Message):
    if m.from_user.id != ADMIN_ID: return
    cur.execute('SELECT id, grade, title FROM topics ORDER BY id DESC LIMIT 15')
    ts = cur.fetchall()
    if not ts: return await m.answer('Mavzular yo\'q.')
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f'❌ {t[1]}-sinf | {t[2][:20]}', callback_data=f'dt_{t[0]}')] for t in ts])
    await m.answer('O\'chirish uchun tanlang:', reply_markup=kb)

@admin_router.callback_query(F.data.startswith('dt_'))
async def del_t2(c: CallbackQuery):
    cur.execute('DELETE FROM topics WHERE id=?', (int(c.data.split('_')[1]),))
    conn.commit()
    await c.message.edit_text('🗑 O\'chirildi!')
@dp.message(CommandStart())
async def start_cmd(m: Message, state: FSMContext):
    await state.clear()
    if m.from_user.id == ADMIN_ID: return await m.answer('👋 Assalomu alaykum, Ustoz! Yangilangan panel tayyor.', reply_markup=admin_kb())
    cur.execute('SELECT full_name, grade, status FROM users WHERE tg_id=?', (m.from_user.id,))
    u = cur.fetchone()
    if u:
        if u[2] == 'approved': return await m.answer(f'👋 Xush kelibsiz, {u[0]} ({u[1]}-sinf)!', reply_markup=user_kb(), protect_content=True)
        return await m.answer('⏳ Arizangiz ko\'rib chiqilmoqda yoki rad etilgan.', protect_content=True)
    await m.answer('👋 Assalomu alaykum! Ro\'yxatdan o\'tish uchun Ism-familiyangizni yozing:', protect_content=True)
    await state.set_state(USt.name)

@dp.message(USt.name)
async def r_name(m: Message, state: FSMContext):
    await state.update_data(name=m.text)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f'{g}-sinf', callback_data=f'rg_{g}') for g in range(5,9)], [InlineKeyboardButton(text=f'{g}-sinf', callback_data=f'rg_{g}') for g in range(9,12)]])
    await m.answer('Sinfingizni tanlang:', reply_markup=kb, protect_content=True)
    await state.set_state(USt.gr)

@dp.callback_query(USt.gr, F.data.startswith('rg_'))
async def r_gr(c: CallbackQuery, state: FSMContext):
    await state.update_data(gr=int(c.data.split('_')[1]))
    await c.message.edit_text('Maktabingiz raqami yoki nomini yozing:')
    await state.set_state(USt.sch)

@dp.message(USt.sch)
async def r_sch(m: Message, state: FSMContext):
    d = await state.get_data()
    uid = m.from_user.id
    cur.execute('INSERT INTO users VALUES (?,?,?,?,"pending",?)', (uid, d['name'], d['gr'], m.text, datetime.now().strftime('%Y-%m-%d')))
    conn.commit()
    await state.clear()
    await m.answer('✅ So\'rovingiz ustozga yuborildi!', protect_content=True)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='✅ Tasdiqlash', callback_data=f'app_{uid}'), InlineKeyboardButton(text='❌ Rad etish', callback_data=f'rej_{uid}')]])
    await bot.send_message(ADMIN_ID, f'🆕 Yangi o\'quvchi:\n👤 {d["name"]}\n🎓 {d["gr"]}-sinf\n🏫 {m.text}', reply_markup=kb)

@dp.message(F.text.in_(['📚 Tarbiya', '⚖️ Huquq']))
async def u_sub(m: Message):
    cur.execute('SELECT status FROM users WHERE tg_id=?', (m.from_user.id,))
    u = cur.fetchone()
    if not u or u[0] != 'approved': return
    sub = 'Tarbiya' if 'Tarbiya' in m.text else 'Huquq'
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f'{g}-sinf', callback_data=f'ug_{sub}_{g}') for g in range(5,9)], [InlineKeyboardButton(text=f'{g}-sinf', callback_data=f'ug_{sub}_{g}') for g in range(9,12)]])
    await m.answer(f'{sub} fani. Sinfni tanlang:', reply_markup=kb, protect_content=True)

@dp.callback_query(F.data.startswith('ug_'))
async def u_gr(c: CallbackQuery):
    _, sub, gr = c.data.split('_')
    cur.execute('SELECT id, title FROM topics WHERE subject=? AND grade=?', (sub, int(gr)))
    ts = cur.fetchall()
    if not ts: return await c.answer('Mavzular hali yo\'q!', show_alert=True)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f'📌 {t[1]}', callback_data=f'tp_{t[0]}')] for t in ts])
    await c.message.edit_text('Mavzuni tanlang:', reply_markup=kb)
@dp.callback_query(F.data.startswith('tp_'))
async def u_tp(c: CallbackQuery):
    tid = int(c.data.split('_')[1])
    cur.execute('SELECT * FROM topics WHERE id=?', (tid,))
    t = cur.fetchone()
    cur.execute('SELECT * FROM questions WHERE topic_id=?', (tid,))
    qs = cur.fetchall()
    btns = []
    if t[4]: btns.append([InlineKeyboardButton(text='📖 Matnni o\'qish', callback_data=f'rd_{tid}')])
    if t[5]: btns.append([InlineKeyboardButton(text='📥 PDF yuklash', callback_data=f'pd_{tid}')])
    if qs: btns.append([InlineKeyboardButton(text=f'📝 Test ({len(qs)} savol)', callback_data=f'st_{tid}')])
    await c.message.edit_text(f'📚 {t[1]} | {t[2]}-sinf\n📌 {t[3]}\n⏱ Savol vaqti: {t[6]} soniya', reply_markup=InlineKeyboardMarkup(inline_keyboard=btns))

@dp.callback_query(F.data.startswith('rd_'))
async def u_rd(c: CallbackQuery):
    cur.execute('SELECT title, theory_text FROM topics WHERE id=?', (int(c.data.split('_')[1]),))
    t = cur.fetchone()
    await c.message.answer(f'📌 {t[0]}\n\n{t[1]}', protect_content=True)
    await c.answer()

@dp.callback_query(F.data.startswith('pd_'))
async def u_pd(c: CallbackQuery):
    cur.execute('SELECT pdf_file_id FROM topics WHERE id=?', (int(c.data.split('_')[1]),))
    await c.message.answer_document(cur.fetchone()[0], protect_content=True)
    await c.answer()

@dp.callback_query(F.data.startswith('st_'))
async def u_st(c: CallbackQuery, state: FSMContext):
    tid = int(c.data.split('_')[1])
    cur.execute('SELECT time_per_question FROM topics WHERE id=?', (tid,))
    tm = cur.fetchone()[0]
    cur.execute('SELECT * FROM questions WHERE topic_id=?', (tid,))
    qs = cur.fetchall()
    await c.message.delete()
    await state.set_state(USt.test)
    await state.update_data(tid=tid, qs=qs, idx=0, sc=0, tm=tm)
    await next_q(c.from_user.id, state)

async def next_q(uid: int, state: FSMContext):
    d = await state.get_data()
    if not d or 'qs' not in d: return
    idx, qs, tm = d['idx'], d['qs'], d['tm']
    if idx >= len(qs):
        sc, tot = d['sc'], len(qs)
        pct = round((sc/tot)*100, 1)
        cur.execute('INSERT INTO results (tg_id,topic_id,score,total_questions,percentage,date_taken) VALUES (?,?,?,?,?,?)', (uid, d['tid'], sc, tot, pct, datetime.now().strftime('%Y-%m-%d %H:%M')))
        conn.commit()
        await state.clear()
        return await bot.send_message(uid, f'🏁 TEST TUGADI!\n✅ Natija: {sc}/{tot} ({pct}%)', reply_markup=user_kb(), protect_content=True)
    q = qs[idx]
    txt = f'❓ Savol {idx+1}/{len(qs)} (⏱ {tm} soniya)\n\n{q[3]}\n\n'
    if q[2] == 'yn':
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='Ha', callback_data=f'an_{idx}_Ha'), InlineKeyboardButton(text='Yo\'q', callback_data=f'an_{idx}_Yo\'q')]])
    else:
        txt += f'A) {q[4]}\nB) {q[5]}\nC) {q[6]}\nD) {q[7]}'
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=x, callback_data=f'an_{idx}_{x}') for x in ['A','B','C','D']]])
    msg = await bot.send_message(uid, txt, reply_markup=kb, protect_content=True)
    asyncio.create_task(q_timer(uid, msg.message_id, idx, tm, state))

async def q_timer(uid: int, mid: int, idx: int, sec: int, state: FSMContext):
    await asyncio.sleep(sec)
    d = await state.get_data()
    if d and d.get('idx') == idx:
        try: await bot.edit_message_text('⏰ Vaqt tugadi!', chat_id=uid, message_id=mid)
        except: pass
        await state.update_data(idx=idx+1)
        await next_q(uid, state)

@dp.callback_query(USt.test, F.data.startswith('an_'))
async def u_an(c: CallbackQuery, state: FSMContext):
    d = await state.get_data()
    _, idx, ans = c.data.split('_')
    idx = int(idx)
    if d.get('idx') != idx: return await c.answer('Vaqt tugagan!', show_alert=True)
    q = d['qs'][idx]
    sc = d['sc'] + (1 if ans == q[8] else 0)
    fb = '✅ To\'g\'ri!' if ans == q[8] else f'❌ Noto\'g\'ri! (To\'g\'ri: {q[8]})'
    await c.message.edit_text(f'{c.message.text}\n\n{fb}')
    await state.update_data(idx=idx+1, sc=sc)
    await asyncio.sleep(1)
    await next_q(c.from_user.id, state)

@dp.message(F.text == '📊 Natijalarim')
async def u_res(m: Message):
    cur.execute('SELECT t.subject, t.grade, t.title, r.score, r.total_questions, r.percentage FROM results r JOIN topics t ON r.topic_id=t.id WHERE r.tg_id=? ORDER BY r.id DESC LIMIT 10', (m.from_user.id,))
    rs = cur.fetchall()
    if not rs: return await m.answer('Hali test ishlamagansiz.', protect_content=True)
    txt = '📊 NATIJALARINGIZ:\n\n' + '\n'.join([f'📌 {r[0]} ({r[1]}-sinf) - {r[2]}: {r[3]}/{r[4]} ({r[5]}%)' for r in rs])
    await m.answer(txt, protect_content=True)

from aiohttp import web
import os
async def handle(request): return web.Response(text="Bot ishlayapti!")
app = web.Application()
app.router.add_get("/", handle)

async def main():
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.environ.get("PORT", 10000))).start()
    dp.include_router(admin_router)
    print('YANGILANGAN BOT ISHGA TUSHDI!')
    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())


