import asyncio, logging, os, sqlite3
from datetime import datetime
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message, CallbackQuery, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
from aiohttp import web
import openpyxl
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas
from reportlab.lib import colors

BOT_TOKEN = '9228648490:AAHKFaTkVSaWU2239QR9bvQAAVlExJ9URK4'
ADMIN_ID = 5936276531

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())
admin_router = Router()
admin_router.message.filter(F.from_user.id == ADMIN_ID)
conn = sqlite3.connect('tarbiya_bot.db')
cursor = conn.cursor()
cursor.execute('CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, full_name TEXT, grade TEXT, status TEXT DEFAULT "pending")')
cursor.execute('CREATE TABLE IF NOT EXISTS topics (id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT, grade TEXT, title TEXT, theory TEXT, pdf_id TEXT, time_limit INTEGER DEFAULT 30)')
cursor.execute('CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, topic_id INTEGER, q_type TEXT, question TEXT, opt_a TEXT, opt_b TEXT, opt_c TEXT, opt_d TEXT, correct TEXT)')
cursor.execute('CREATE TABLE IF NOT EXISTS results (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, topic_id INTEGER, score INTEGER, total INTEGER, percent REAL, created_at TEXT)')
conn.commit()

class RegState(StatesGroup):
    full_name = State()
    grade = State()

class TopicState(StatesGroup):
    subject = State()
    grade = State()
    title = State()
    theory = State()
    pdf = State()
    time_limit = State()

class QuestionState(StatesGroup):
    topic_id = State()
    question = State()
    opt_a = State()
    opt_b = State()
    opt_c = State()
    opt_d = State()
    correct = State()

class BulkUploadState(StatesGroup):
    waiting_file = State()

class BroadcastState(StatesGroup):
    target = State()
    text = State()

def admin_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text='➕ Yangi mavzu'), KeyboardButton(text="❓ Test qo'shish")],[KeyboardButton(text='📦 Ommaviy yuklash'), KeyboardButton(text="📢 E'lon yuborish")],[KeyboardButton(text='📊 Reyting'), KeyboardButton(text='📥 Excel yuklash')],[KeyboardButton(text="🗑 Mavzuni o'chirish")]], resize_keyboard=True)

def student_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text='📚 Tarbiya'), KeyboardButton(text='⚖️ Huquq')],[KeyboardButton(text='🏆 Mening natijalarim')]], resize_keyboard=True)

def grades_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text='5-sinf'), KeyboardButton(text='6-sinf'), KeyboardButton(text='7-sinf')],[KeyboardButton(text='8-sinf'), KeyboardButton(text='9-sinf'), KeyboardButton(text='10-sinf')],[KeyboardButton(text='11-sinf'), KeyboardButton(text='🔙 Bekor qilish')]], resize_keyboard=True)

def generate_certificate(full_name, grade, subject, topic_title, score, total, percent):
    fn = f'cert_{datetime.now().strftime("%H%M%S%f")}.pdf'
    c = canvas.Canvas(fn, pagesize=landscape(A4))
    w, h = landscape(A4)
    c.setStrokeColor(colors.HexColor('#1B5E20'))
    c.setLineWidth(6)
    c.rect(25, 25, w-50, h-50)
    c.setFillColor(colors.HexColor('#1B5E20'))
    c.setFont('Helvetica-Bold', 36)
    c.drawCentredString(w/2, h-105, 'SERTIFIKAT')
    c.setFillColor(colors.black)
    c.setFont('Helvetica-Bold', 26)
    c.drawCentredString(w/2, h-210, f'{full_name.upper()} ({grade})')
    c.setFont('Helvetica', 15)
    ct = topic_title.encode('ascii', 'ignore').decode('ascii') or 'Mavzu'
    c.drawCentredString(w/2, h-265, f'Fan: {subject} | Mavzu: {ct[:55]}')
    c.setFillColor(colors.HexColor('#1B5E20'))
    c.setFont('Helvetica-Bold', 20)
    c.drawCentredString(w/2, h-315, f'Natija: {score}/{total} ({percent:.0f}%) - ALO!')
    c.save()
    return fn

@dp.message(CommandStart())
async def cmd_start(m: Message, state: FSMContext):
    await state.clear()
    if m.from_user.id == ADMIN_ID:
        await m.answer('Assalomu alaykum, Ustoz! Yangilangan Aqlli Panel tayyor:', reply_markup=admin_kb())
        return
    cursor.execute('SELECT status, full_name FROM users WHERE user_id=?', (m.from_user.id,))
    u = cursor.fetchone()
    if u:
        if u[0]=='approved': await m.answer(f'Xush kelibsiz, {u[1]}!', reply_markup=student_kb())
        elif u[0]=='pending': await m.answer('Arizangiz ustoz tasdigida.')
        else: await m.answer('Arizangiz rad etilgan.')
    else:
        await m.answer('Ism va Familiyangizni yozing:')
        await state.set_state(RegState.full_name)

@dp.message(RegState.full_name)
async def reg_name(m: Message, state: FSMContext):
    await state.update_data(full_name=m.text.strip())
    await m.answer('Sinfingizni tanlang:', reply_markup=grades_kb())
    await state.set_state(RegState.grade)

@dp.message(RegState.grade)
async def reg_grade(m: Message, state: FSMContext):
    if m.text not in ['5-sinf','6-sinf','7-sinf','8-sinf','9-sinf','10-sinf','11-sinf']:
        await m.answer('Tugmalardan birini tanlang:')
        return
    d = await state.get_data()
    cursor.execute('INSERT OR REPLACE INTO users VALUES (?,?,?,"pending")', (m.from_user.id, d['full_name'], m.text))
    conn.commit()
    await state.clear()
    await m.answer('Sorovingiz ustozga yuborildi.')
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='Tasdiqlash', callback_data=f'app_{m.from_user.id}'), InlineKeyboardButton(text='Rad etish', callback_data=f'rej_{m.from_user.id}')]])
    await bot.send_message(ADMIN_ID, f'Yangi oquvchi: {d["full_name"]} ({m.text})', reply_markup=kb)

@admin_router.callback_query(F.data.startswith('app_'))
async def app_u(c: CallbackQuery):
    uid = int(c.data.split('_')[1])
    cursor.execute('UPDATE users SET status="approved" WHERE user_id=?', (uid,))
    conn.commit()
    await c.message.edit_text(c.message.text + '\n\nTASDIQLANDI')
    try: await bot.send_message(uid, 'Arizangiz tasdiqlandi!', reply_markup=student_kb())
    except: pass

@admin_router.callback_query(F.data.startswith('rej_'))
async def rej_u(c: CallbackQuery):
    uid = int(c.data.split('_')[1])
    cursor.execute('UPDATE users SET status="rejected" WHERE user_id=?', (uid,))
    conn.commit()
    await c.message.edit_text(c.message.text + '\n\nRAD ETILDI')

@admin_router.message(F.text == '🔙 Bekor qilish')
async def cancel_act(m: Message, state: FSMContext):
    await state.clear()
    await m.answer('Bekor qilindi.', reply_markup=admin_kb())

@admin_router.message(F.text == '➕ Yangi mavzu')
async def add_t1(m: Message, state: FSMContext):
    await m.answer('Fanni tanlang:', reply_markup=ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text='Tarbiya'), KeyboardButton(text='Huquq')],[KeyboardButton(text='🔙 Bekor qilish')]], resize_keyboard=True))
    await state.set_state(TopicState.subject)

@admin_router.message(TopicState.subject)
async def add_t2(m: Message, state: FSMContext):
    if m.text not in ['Tarbiya','Huquq']: return
    await state.update_data(subject=m.text)
    await m.answer('Sinfni tanlang:', reply_markup=grades_kb())
    await state.set_state(TopicState.grade)

@admin_router.message(TopicState.grade)
async def add_t3(m: Message, state: FSMContext):
    await state.update_data(grade=m.text)
    await m.answer('Mavzu nomini yozing:')
    await state.set_state(TopicState.title)

@admin_router.message(TopicState.title)
async def add_t4(m: Message, state: FSMContext):
    await state.update_data(title=m.text)
    await m.answer('Nazariy matnni yozing (bolmasa - yuboring):')
    await state.set_state(TopicState.theory)

@admin_router.message(TopicState.theory)
async def add_t5(m: Message, state: FSMContext):
    await state.update_data(theory='' if m.text=='-' else m.text)
    await m.answer('PDF fayl yuboring (bolmasa - yuboring):')
    await state.set_state(TopicState.pdf)

@admin_router.message(TopicState.pdf)
async def add_t6(m: Message, state: FSMContext):
    await state.update_data(pdf_id=m.document.file_id if m.document else '')
    await m.answer('Har bir savolga necha soniya? (Masalan: 30):')
    await state.set_state(TopicState.time_limit)

@admin_router.message(TopicState.time_limit)
async def add_t7(m: Message, state: FSMContext):
    if not m.text.isdigit(): return
    d = await state.get_data()
    cursor.execute('INSERT INTO topics (subject,grade,title,theory,pdf_id,time_limit) VALUES (?,?,?,?,?,?)', (d['subject'],d['grade'],d['title'],d['theory'],d['pdf_id'],int(m.text)))
    conn.commit()
    await state.clear()
    await m.answer(f'Mavzu saqlandi: {d["title"]}', reply_markup=admin_kb())

@admin_router.message(F.text == "❓ Test qo'shish")
async def add_q1(m: Message, state: FSMContext):
    cursor.execute('SELECT id,subject,grade,title FROM topics ORDER BY id DESC LIMIT 30')
    ts = cursor.fetchall()
    if not ts: return await m.answer('Avval mavzu qoshing!')
    btns = [[InlineKeyboardButton(text=f'{t[1]} | {t[2]} | {t[3][:25]}', callback_data=f'qt_{t[0]}')] for t in ts]
    await m.answer('Mavzuni tanlang:', reply_markup=InlineKeyboardMarkup(inline_keyboard=btns))

@admin_router.callback_query(F.data.startswith('qt_'))
async def add_q2(c: CallbackQuery, state: FSMContext):
    await state.update_data(topic_id=int(c.data.split('_')[1]))
    await c.message.answer('Savol matnini yozing:')
    await state.set_state(QuestionState.question)

@admin_router.message(QuestionState.question)
async def add_q3(m: Message, state: FSMContext):
    await state.update_data(question=m.text)
    await m.answer('A variantini yozing:')
    await state.set_state(QuestionState.opt_a)

@admin_router.message(QuestionState.opt_a)
async def add_q4(m: Message, state: FSMContext):
    await state.update_data(opt_a=m.text)
    await m.answer('B variantini yozing:')
    await state.set_state(QuestionState.opt_b)

@admin_router.message(QuestionState.opt_b)
async def add_q5(m: Message, state: FSMContext):
    await state.update_data(opt_b=m.text)
    await m.answer('C variantini yozing:')
    await state.set_state(QuestionState.opt_c)

@admin_router.message(QuestionState.opt_c)
async def add_q6(m: Message, state: FSMContext):
    await state.update_data(opt_c=m.text)
    await m.answer('D variantini yozing:')
    await state.set_state(QuestionState.opt_d)

@admin_router.message(QuestionState.opt_d)
async def add_q7(m: Message, state: FSMContext):
    await state.update_data(opt_d=m.text)
    await m.answer('Togri javob harfini yozing (A, B, C yoki D):')
    await state.set_state(QuestionState.correct)

@admin_router.message(QuestionState.correct)
async def add_q8(m: Message, state: FSMContext):
    ans = m.text.strip().upper()
    if ans not in ['A','B','C','D']: return await m.answer('Faqat A, B, C yoki D yozing:')
    d = await state.get_data()
    cursor.execute('INSERT INTO questions (topic_id,q_type,question,opt_a,opt_b,opt_c,opt_d,correct) VALUES (?,"4opt",?,?,?,?,?,?)', (d['topic_id'],d['question'],d['opt_a'],d['opt_b'],d['opt_c'],d['opt_d'],ans))
    conn.commit()
    await state.clear()
    await m.answer('Savol saqlandi!', reply_markup=admin_kb())

@admin_router.message(F.text == '📦 Ommaviy yuklash')
async def bulk1(m: Message, state: FSMContext):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(['Fan','Sinf','Mavzu_nomi','Nazariya','Savol','A','B','C','D','Togri_javob','Soniya'])
    ws.append(['Tarbiya','7-sinf','1-mavzu: Inson - ezgulik ijodkori','Inson yaratuvchanlik qudratiga ega.','7-sinf Tarbiya darsligining bosh sarlavhasi nima?','Baxt va muvaffaqiyat sirlari','Oliy maqsad','Kelajak sari','Odob xazinasi','A',30])
    fn = 'Shablon_34_mavzu.xlsx'
    wb.save(fn)
    await m.answer_document(FSInputFile(fn), caption='Tayyor Excel shablon! Ichiga 34 ta mavzu va testlarni joylab menga qayta yuboring.')
    os.remove(fn)
    await state.set_state(BulkUploadState.waiting_file)

@admin_router.message(F.document)
async def bulk2(m: Message, state: FSMContext):
    if not m.document.file_name.endswith('.xlsx'): return await m.answer('Faqat .xlsx fayl yuboring!')
    f = await bot.get_file(m.document.file_id)
    tp = f'up_{m.message_id}.xlsx'
    await bot.download_file(f.file_path, tp)
    wb = openpyxl.load_workbook(tp)
    ws = wb.active
    ta, qa = 0, 0
    for r in ws.iter_rows(min_row=2, values_only=True):
        if not r or not r[0] or not r[2]: continue
        subj, grade, title = str(r[0]).strip(), str(r[1] or '7-sinf').strip(), str(r[2]).strip()
        theory = str(r[3] or '').strip()
        qt = str(r[4] or '').strip() if len(r)>4 and r[4] else ''
        oa = str(r[5] or '').strip() if len(r)>5 and r[5] else ''
        ob = str(r[6] or '').strip() if len(r)>6 and r[6] else ''
        oc = str(r[7] or '').strip() if len(r)>7 and r[7] else ''
        od = str(r[8] or '').strip() if len(r)>8 and r[8] else ''
        cor = str(r[9] or 'A').strip().upper() if len(r)>9 and r[9] else 'A'
        tl = int(r[10]) if len(r)>10 and r[10] and str(r[10]).isdigit() else 30
        cursor.execute('SELECT id FROM topics WHERE subject=? AND grade=? AND title=?', (subj,grade,title))
        ex = cursor.fetchone()
        if ex: tid = ex[0]
        else:
            cursor.execute('INSERT INTO topics (subject,grade,title,theory,pdf_id,time_limit) VALUES (?,?,?,?,",?)', (subj,grade,title,theory,tl))
            tid = cursor.lastrowid
            ta += 1
        if qt and oa:
            cursor.execute('INSERT INTO questions (topic_id,q_type,question,opt_a,opt_b,opt_c,opt_d,correct) VALUES (?,4opt,?,?,?,?,?,?)', (tid,qt,oa,ob,oc,od,cor))
            qa += 1
    conn.commit()
    os.remove(tp)
    await state.clear()
    await m.answer(f'Yuklash yakunlandi! Yangi mavzular: {ta} ta, Savollar: {qa} ta', reply_markup=admin_kb())

@admin_router.message(F.text == "📢 E'lon yuborish")
async def bc1(m: Message, state: FSMContext):
    kb = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="Barcha o'quvchilarga")],[KeyboardButton(text='5-sinf'),KeyboardButton(text='6-sinf'),KeyboardButton(text='7-sinf')],[KeyboardButton(text='8-sinf'),KeyboardButton(text='9-sinf'),KeyboardButton(text='10-sinf')],[KeyboardButton(text='11-sinf'),KeyboardButton(text='🔙 Bekor qilish')]], resize_keyboard=True)
    await m.answer('Kimga elon yuborasiz?', reply_markup=kb)
    await state.set_state(BroadcastState.target)

@admin_router.message(BroadcastState.target)
async def bc2(m: Message, state: FSMContext):
    await state.update_data(target=m.text)
    await m.answer('Elon matnini yozing:')
    await state.set_state(BroadcastState.text)

@admin_router.message(BroadcastState.text)
async def bc3(m: Message, state: FSMContext):
    t = (await state.get_data())['target']
    if t == "Barcha o'quvchilarga": cursor.execute('SELECT user_id FROM users WHERE status="approved"')
    else: cursor.execute('SELECT user_id FROM users WHERE status="approved" AND grade=?', (t,))
    s = 0
    for u in cursor.fetchall():
        try:
            await bot.send_message(u[0], f'USTOZ ELONI ({t}):\n\n{m.text}')
            s += 1
        except: pass
    await state.clear()
    await m.answer(f'Elon {s} ta oquvchiga yuborildi!', reply_markup=admin_kb())

@admin_router.message(F.text == '📊 Reyting')
async def rt1(m: Message):
    cursor.execute('SELECT u.full_name,u.grade,t.title,r.score,r.total,r.percent FROM results r JOIN users u ON r.user_id=u.user_id JOIN topics t ON r.topic_id=t.id ORDER BY r.id DESC LIMIT 20')
    rows = cursor.fetchall()
    if not rows: return await m.answer('Natijalar yoq.')
    await m.answer('Songgi natijalar:\n\n' + '\n'.join([f'{i}. {r[0]} ({r[1]}) - {r[2][:20]}: {r[3]}/{r[4]} ({r[5]:.0f}%)' for i,r in enumerate(rows,1)]))

@admin_router.message(F.text == '📥 Excel yuklash')
async def ex1(m: Message):
    cursor.execute('SELECT u.full_name,u.grade,t.subject,t.title,r.score,r.total,r.percent,r.created_at FROM results r JOIN users u ON r.user_id=u.user_id JOIN topics t ON r.topic_id=t.id ORDER BY r.id DESC')
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(['Oquvchi','Sinf','Fan','Mavzu','Togri','Jami','Foiz','Sana'])
    for r in cursor.fetchall(): ws.append(list(r))
    fn = f'Reyting_{datetime.now().strftime("%Y%m%d_%H%M")}.xlsx'
    wb.save(fn)
    await m.answer_document(FSInputFile(fn), caption='Reyting (Excel)')
    os.remove(fn)

@admin_router.message(F.text == "🗑 Mavzuni o'chirish")
async def dl1(m: Message):
    cursor.execute('SELECT id,subject,grade,title FROM topics ORDER BY id DESC LIMIT 30')
    ts = cursor.fetchall()
    if not ts: return await m.answer('Mavzular yoq.')
    await m.answer('Tanlang:', reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f'{t[1]} | {t[2]} | {t[3][:22]}', callback_data=f'del_{t[0]}')] for t in ts]))

@admin_router.callback_query(F.data.startswith('del_'))
async def dl2(c: CallbackQuery):
    tid = int(c.data.split('_')[1])
    cursor.execute('DELETE FROM questions WHERE topic_id=?', (tid,))
    cursor.execute('DELETE FROM topics WHERE id=?', (tid,))
    conn.commit()
    await c.message.edit_text('Mavzu ochirildi.')

@dp.message(F.text.in_(['📚 Tarbiya','⚖️ Huquq']))
async def st1(m: Message):
    subj = 'Tarbiya' if 'Tarbiya' in m.text else 'Huquq'
    cursor.execute('SELECT grade,status FROM users WHERE user_id=?', (m.from_user.id,))
    u = cursor.fetchone()
    if not u or u[1]!='approved': return await m.answer('Tasdiqlanmagansiz.')
    cursor.execute('SELECT id,title FROM topics WHERE subject=? AND grade=?', (subj,u[0]))
    ts = cursor.fetchall()
    if not ts: return await m.answer('Mavzular yoq.')
    await m.answer('Mavzuni tanlang:', reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t[1], callback_data=f'st_{t[0]}')] for t in ts]))

@dp.callback_query(F.data.startswith('st_'))
async def st2(c: CallbackQuery):
    tid = int(c.data.split('_')[1])
    cursor.execute('SELECT title,theory,pdf_id,time_limit FROM topics WHERE id=?', (tid,))
    t = cursor.fetchone()
    if not t: return
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='Testni boshlash', callback_data=f'quiz_{tid}')]])
    txt = f'{t[0]}\nHar savolga: {t[3]} soniya\n\n{t[1]}'
    if t[2]: await c.message.answer_document(t[2], caption=txt[:1000], reply_markup=kb)
    else: await c.message.answer(txt[:4000], reply_markup=kb)

user_quiz = {}

@dp.callback_query(F.data.startswith('quiz_'))
async def qz1(c: CallbackQuery):
    tid = int(c.data.split('_')[1])
    cursor.execute('SELECT id,question,opt_a,opt_b,opt_c,opt_d,correct FROM questions WHERE topic_id=?', (tid,))
    qs = cursor.fetchall()
    if not qs: return await c.message.answer('Test savollari yoq.')
    user_quiz[c.from_user.id] = {'topic_id':tid,'questions':qs,'idx':0,'score':0,'mistakes':[]}
    await send_q(c.from_user.id, c.message)

async def send_q(uid, msg):
    qd = user_quiz.get(uid)
    if not qd: return
    idx, qs = qd['idx'], qd['questions']
    if idx >= len(qs):
        sc, tot, tid = qd['score'], len(qs), qd['topic_id']
        pct = (sc/tot)*100
        cursor.execute('INSERT INTO results (user_id,topic_id,score,total,percent,created_at) VALUES (?,?,?,?,?,?)', (uid,tid,sc,tot,pct,datetime.now().strftime('%d.%m.%Y %H:%M')))
        conn.commit()
        rt = f'TEST YAKUNLANDI!\n\nTogri: {sc}/{tot} ({pct:.0f}%)\n'
        if qd['mistakes']: rt += '\nXatolar tahlili:\n' + '\n'.join([f'- {x}' for x in qd['mistakes'][:10]])
        await msg.answer(rt[:4000], reply_markup=student_kb())
        if pct >= 80:
            cursor.execute('SELECT full_name,grade FROM users WHERE user_id=?', (uid,))
            u = cursor.fetchone()
            cursor.execute('SELECT subject,title FROM topics WHERE id=?', (tid,))
            t = cursor.fetchone()
            if u and t:
                cf = generate_certificate(u[0],u[1],t[0],t[1],sc,tot,pct)
                await msg.answer_document(FSInputFile(cf), caption='Tabriklaymiz! 80%+ natija uchun PDF Sertifikatingiz!')
                os.remove(cf)
        del user_quiz[uid]
        return
    q = qs[idx]
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f'A) {q[2]}',callback_data='ans_A')],[InlineKeyboardButton(text=f'B) {q[3]}',callback_data='ans_B')],[InlineKeyboardButton(text=f'C) {q[4]}',callback_data='ans_C')],[InlineKeyboardButton(text=f'D) {q[5]}',callback_data='ans_D')]])
    await msg.answer(f'{idx+1}/{len(qs)}-savol:\n\n{q[1]}', reply_markup=kb)

@dp.callback_query(F.data.startswith('ans_'))
async def qz2(c: CallbackQuery):
    uid = c.from_user.id
    qd = user_quiz.get(uid)
    if not qd: return
    ch = c.data.split('_')[1]
    q = qd['questions'][qd['idx']]
    cor = q[6]
    opts = {'A':q[2],'B':q[3],'C':q[4],'D':q[5]}
    if ch == cor:
        qd['score'] += 1
        await c.message.edit_text(f'{c.message.text}\n\nTogri ({ch})')
    else:
        await c.message.edit_text(f'{c.message.text}\n\nXato! Siz: {ch} | Togri: {cor}')
        qd['mistakes'].append(f'{q[1][:45]}... -> Togri: {cor}) {opts.get(cor,"")}')
    qd['idx'] += 1
    await send_q(uid, c.message)

@dp.message(F.text == '🏆 Mening natijalarim')
async def my_r(m: Message):
    cursor.execute('SELECT t.title,r.score,r.total,r.percent,r.created_at FROM results r JOIN topics t ON r.topic_id=t.id WHERE r.user_id=? ORDER BY r.id DESC LIMIT 10', (m.from_user.id,))
    rows = cursor.fetchall()
    if not rows: return await m.answer('Natijalar yoq.')
    await m.answer('Natijalaringiz:\n\n' + '\n'.join([f'{r[0][:25]}: {r[1]}/{r[2]} ({r[3]:.0f}%) - {r[4]}' for r in rows]))

async def handle(req): return web.Response(text='Bot 24/7 ishlayapti!')
app = web.Application()
app.router.add_get('/', handle)

async def main():
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, '0.0.0.0', int(os.environ.get('PORT', 10000))).start()
    dp.include_router(admin_router)
    await dp.start_polling(bot)

if __name__ == '__main__': asyncio.run(main())
