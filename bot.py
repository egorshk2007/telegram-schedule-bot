import asyncio
import json
import os
from datetime import datetime, timedelta

import pytz
from aiogram import Bot, Dispatcher, F
from aiogram.types import (Message, CallbackQuery, InlineKeyboardMarkup,
                           InlineKeyboardButton, InputMediaPhoto, FSInputFile)
from aiogram.filters import Command
from PIL import Image, ImageDraw, ImageFont

# ---------- НАСТРОЙКИ ----------
import os
BOT_TOKEN = os.getenv("BOT_TOKEN", "8200092416:AAGZZLSSP_oH2qqCzG8ZfmAwNRIxk5FgUt0")
TIMEZONE = pytz.timezone("Europe/Moscow")
FONT_PATH = "DejaVuSans.ttf"         # должны лежать в папке с ботом
FONT_BOLD_PATH = "DejaVuSans-Bold.ttf"

# ---------- РАСПИСАНИЕ ЗВОНКОВ ----------
MONDAY_LESSON_TIMES = [
    ("12:50", "13:35"),   # 0-й урок
    ("13:40", "14:25"),   # 1-й урок
    ("14:30", "15:15"),   # 2-й урок
    ("15:30", "16:15"),   # 3-й урок
    ("16:20", "17:05"),   # 4-й урок
]

REGULAR_LESSON_TIMES = [
    ("12:30", "13:15"),   # 0-й урок
    ("13:25", "14:10"),   # 1-й урок
    ("14:15", "15:00"),   # 2-й урок
    ("15:15", "16:00"),   # 3-й урок
    ("16:05", "16:50"),   # 4-й урок
]

def get_lesson_times(day_name):
    if day_name == "monday":
        return MONDAY_LESSON_TIMES
    elif day_name in ("tuesday", "wednesday", "thursday", "friday"):
        return REGULAR_LESSON_TIMES
    else:
        return []

# ---------- ШКОЛЬНЫЕ УРОКИ ----------
SCHOOL_SCHEDULE = {
    "monday":    ["Литературное чтение", "Русский язык", "Физкультура", "Математика", None],
    "tuesday":   ["Английский язык", "Русский язык", "Математика", "Литературное чтение", "ИЗО"],
    "wednesday": ["Литературное чтение", "Физкультура", "Русский язык", "Окружающий мир", "Труд"],
    "thursday":  ["Физкультура", "Английский язык", "Русский язык", "Математика", "Окружающий мир"],
    "friday":    ["Литературное чтение", "Музыка", "Русский язык", "Математика", None],
    "saturday":  [],
    "sunday":    []
}

# ---------- ВНЕУРОЧНЫЕ ЗАНЯТИЯ ----------
EXTRA_SCHEDULE = {
    "monday":    [{"start": "17:30", "end": "19:00", "name": "КУДО"}],
    "tuesday":   [],
    "wednesday": [
        {"start": "10:30", "end": "12:00", "name": "Вокруг света"},
        {"start": "17:30", "end": "19:00", "name": "КУДО"}
    ],
    "thursday":  [{"start": "9:00", "end": "10:00", "name": "Английский язык"}],
    "friday":    [{"start": "17:30", "end": "19:00", "name": "КУДО"}],
    "saturday":  [
        {"start": "9:00", "end": "10:30", "name": "Вокруг света"},
        {"start": "11:00", "end": "12:00", "name": "Плавание"},
        {"start": "13:00", "end": "14:00", "name": "Английский язык"}
    ],
    "sunday":    []
}

# ---------- НАЗВАНИЯ ДНЕЙ ----------
DAYS_RU = {
    "monday": "Понедельник",
    "tuesday": "Вторник",
    "wednesday": "Среда",
    "thursday": "Четверг",
    "friday": "Пятница",
    "saturday": "Суббота",
    "sunday": "Воскресенье"
}
DAYS_ORDER = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday"]

# ---------- ХРАНЕНИЕ ПОДПИСЧИКОВ ----------
subscribers = set()
SUBSCRIBERS_FILE = "subscribers.json"
if os.path.exists(SUBSCRIBERS_FILE):
    with open(SUBSCRIBERS_FILE, "r") as f:
        subscribers = set(json.load(f))
else:
    subscribers = set()

def save_subscribers():
    with open(SUBSCRIBERS_FILE, "w") as f:
        json.dump(list(subscribers), f)

user_context = {}

# ---------- ГЕНЕРАЦИЯ ИЗОБРАЖЕНИЙ ----------
def get_day_schedule(day_name):
    """Объединяем школьные уроки и внеурочные занятия, сортируем по времени"""
    combined = []
    # Школьные уроки
    lessons = SCHOOL_SCHEDULE.get(day_name, [])
    lesson_times = get_lesson_times(day_name)
    for i, name in enumerate(lessons):
        if name and i < len(lesson_times):
            start, end = lesson_times[i]
            combined.append((f"{start} – {end}", name))
    # Внеурочные занятия
    for extra in EXTRA_SCHEDULE.get(day_name, []):
        combined.append((f"{extra['start']} – {extra['end']}", extra['name']))

    # Сортировка: берём время начала из первого элемента кортежа
    def to_minutes(entry):
        time_str = entry[0]          # например, "12:50 – 13:35"
        start_str = time_str.split(" – ")[0]  # "12:50"
        h, m = map(int, start_str.split(":"))
        return h * 60 + m

    combined.sort(key=to_minutes)
    return combined
def create_schedule_image(title, lines, width=800, height_per_line=60):
    img = Image.new("RGB", (width, 120 + len(lines) * height_per_line), "white")
    draw = ImageDraw.Draw(img)
    try:
        font_title = ImageFont.truetype(FONT_BOLD_PATH, 30)
        font_text = ImageFont.truetype(FONT_PATH, 24)
    except:
        font_title = ImageFont.load_default()
        font_text = ImageFont.load_default()

    draw.text((30, 20), title, font=font_title, fill="black")
    draw.line([(30, 70), (width - 30, 70)], fill="gray", width=2)

    y = 90
    for time_str, name in lines:
        draw.text((30, y), time_str, font=font_text, fill="darkblue")
        draw.text((280, y), name, font=font_text, fill="black")
        y += height_per_line
    return img

def generate_day_image(day_name, date_str=None):
    if date_str is None:
        today = datetime.now(TIMEZONE).date()
        target = today + timedelta((list(DAYS_ORDER).index(day_name) - today.weekday()) % 7)
        date_str = target.strftime("%d.%m.%Y")
    title = f"{DAYS_RU[day_name]} • {date_str}"
    lines = get_day_schedule(day_name)
    return create_schedule_image(title, lines)

def generate_week_image():
    imgs = []
    for day in DAYS_ORDER:
        if day == "sunday":
            continue
        lines = get_day_schedule(day)
        title = f"{DAYS_RU[day]}"
        img = create_schedule_image(title, lines, width=700, height_per_line=50)
        imgs.append(img)
    total_height = sum(i.height for i in imgs) + 10 * (len(imgs) - 1)
    result = Image.new("RGB", (700, total_height), "white")
    y_offset = 0
    for img in imgs:
        result.paste(img, (0, y_offset))
        y_offset += img.height + 10
    return result

def generate_select_day_image():
    img = Image.new("RGB", (400, 100), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype(FONT_PATH, 28)
    except:
        font = ImageFont.load_default()
    draw.text((20, 30), "Выберите день недели:", font=font, fill="black")
    return img

# ---------- КЛАВИАТУРЫ ----------
def daily_keyboard(day):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📅 Расписание", callback_data=f"show_week:from_day={day}")]
    ])

def week_keyboard(from_day):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Назад", callback_data=f"show_daily:day={from_day}")],
        [InlineKeyboardButton(text="📆 Выбрать день", callback_data=f"select_day:from_day={from_day}")]
    ])

def select_day_keyboard(from_day):
    buttons = [
        [InlineKeyboardButton(text=DAYS_RU[d], callback_data=f"show_daily:day={d}:from_select=1:select_from_day={from_day}")]
        for d in DAYS_ORDER if d != "sunday"
    ]
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data=f"show_week:from_day={from_day}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def day_with_back_keyboard(day, select_from_day):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Назад", callback_data=f"select_day:from_day={select_from_day}")],
        [InlineKeyboardButton(text="📅 Расписание", callback_data=f"show_week:from_day={day}")]
    ])

# ---------- БОТ ----------
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

@dp.message(Command("start"))
async def start_command(message: Message):
    user_id = message.chat.id
    subscribers.add(user_id)
    save_subscribers()
    tz = TIMEZONE
    tomorrow = (datetime.now(tz) + timedelta(days=1)).strftime("%A").lower()
    day = tomorrow if tomorrow in DAYS_ORDER else "monday"
    img = generate_day_image(day)
    img.save("temp_daily.jpg")
    photo = FSInputFile("temp_daily.jpg")
    msg = await message.answer_photo(
        photo=photo,
        caption=f"Расписание на {DAYS_RU[day]}",
        reply_markup=daily_keyboard(day)
    )
    user_context[user_id] = {"view": "daily", "day": day, "message_id": msg.message_id}

@dp.callback_query()
async def handle_callback(callback: CallbackQuery):
    user_id = callback.from_user.id
    data = callback.data
    params = {}
    if ":" in data:
        action, rest = data.split(":", 1)
        for pair in rest.split(":"):
            if "=" in pair:
                k, v = pair.split("=", 1)
                params[k] = v
    else:
        action = data

    try:
        if action == "show_daily":
            day = params["day"]
            from_select = params.get("from_select")
            select_from_day = params.get("select_from_day")
            img = generate_day_image(day)
            img.save("temp_daily.jpg")
            media = InputMediaPhoto(media=FSInputFile("temp_daily.jpg"),
                                    caption=f"Расписание на {DAYS_RU[day]}")
            if from_select:
                keyboard = day_with_back_keyboard(day, select_from_day)
            else:
                keyboard = daily_keyboard(day)
            await callback.message.edit_media(media=media, reply_markup=keyboard)
            user_context[user_id] = {"view": "daily", "day": day, "message_id": callback.message.message_id}

        elif action == "show_week":
            from_day = params["from_day"]
            img = generate_week_image()
            img.save("temp_week.jpg")
            media = InputMediaPhoto(media=FSInputFile("temp_week.jpg"),
                                    caption="Расписание на неделю")
            keyboard = week_keyboard(from_day)
            await callback.message.edit_media(media=media, reply_markup=keyboard)
            user_context[user_id] = {"view": "week", "day": from_day, "message_id": callback.message.message_id}

        elif action == "select_day":
            from_day = params["from_day"]
            img = generate_select_day_image()
            img.save("temp_select.jpg")
            media = InputMediaPhoto(media=FSInputFile("temp_select.jpg"),
                                    caption="Выберите день недели:")
            keyboard = select_day_keyboard(from_day)
            await callback.message.edit_media(media=media, reply_markup=keyboard)
            user_context[user_id] = {"view": "select_day", "day": from_day, "message_id": callback.message.message_id}

        await callback.answer()
    except Exception as e:
        print(e)
        await callback.answer("Ошибка, попробуйте снова.", show_alert=True)

# ---------- АВТОРАССЫЛКА ----------
async def scheduler():
    tz = TIMEZONE
    last_date = None
    while True:
        now = datetime.now(tz)
        if now.hour == 21 and now.minute == 0 and now.date() != last_date:
            last_date = now.date()
            tomorrow = (now + timedelta(days=1)).strftime("%A").lower()
            if tomorrow not in DAYS_ORDER:
                tomorrow = "monday"
            img = generate_day_image(tomorrow)
            img.save("temp_scheduled.jpg")
            for user_id in subscribers.copy():
                try:
                    await bot.send_photo(
                        chat_id=user_id,
                        photo=FSInputFile("temp_scheduled.jpg"),
                        caption=f"Добрый вечер! Расписание на завтра ({DAYS_RU[tomorrow]}):",
                        reply_markup=daily_keyboard(tomorrow)
                    )
                except Exception as e:
                    print(f"Ошибка отправки {user_id}: {e}")
        await asyncio.sleep(30)

async def main():
    asyncio.create_task(scheduler())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())