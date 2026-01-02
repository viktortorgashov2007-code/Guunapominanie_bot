import telebot
from telebot import types
import datetime
import threading

bot = telebot.TeleBot("8568668113:AAHhfwRp_xB67m81nDUsJMo8JGkSkan2JRw")

# Хранилище задач
tasks = {}  # {chat_id: [ {name, priority, time, repeat, timer}, ... ]}
user_temp = {}  # временные данные при создании задачи

# ======================================================
# START
# ======================================================
@bot.message_handler(commands=["start"])
def start_message(message):
    text = (
        "Привет! 👋\n\n"
        "Я — умный бот-напоминалка.\n"
        "Вот что я умею:\n"
        "• Создавать задачи по матрице Эйзенхауэра\n"
        "• Напоминать в нужное время\n"
        "• Делать повторяющиеся напоминания\n"
        "• Показывать список задач\n"
        "• Удалять задачи \n\n"
        "Чтобы создать задачу, введи команду:\n /reminder\n"
        "Чтобы посмотреть и удалить все задачи, введи команду /tasks"
    )
    bot.send_message(message.chat.id, text)


# ======================================================
# СОЗДАНИЕ ЗАДАЧИ /reminder
# ======================================================
@bot.message_handler(commands=["reminder"])
def reminder_message(message):
    bot.send_message(message.chat.id, "Введите название задачи:")
    bot.register_next_step_handler(message, set_name)

def set_name(message):
    chat = message.chat.id
    user_temp[chat] = {"name": message.text}

    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    markup.add("🔥 Срочно и важно", "⭐ Важно, но не срочно")
    markup.add("⏰ Срочно, не важно", "💤 Не срочно, не важно")

    bot.send_message(chat, "Выберите категорию задачи:", reply_markup=markup)
    bot.register_next_step_handler(message, set_priority)

def set_priority(message):
    chat = message.chat.id
    choice = message.text

    valid = ["🔥 Срочно и важно", "⭐ Важно, но не срочно", "⏰ Срочно, не важно", "💤 Не срочно, не важно"]
    if choice not in valid:
        bot.send_message(chat, "Пожалуйста, выберите кнопку.")
        return bot.register_next_step_handler(message, set_priority)

    user_temp[chat]["priority"] = choice

    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    markup.add("Через 5 минут", "Через 1 час")
    markup.add("Сегодня позже", "Завтра утром")
    markup.add("Выбрать вручную")

    bot.send_message(chat, "Выберите время задачи:", reply_markup=markup)
    bot.register_next_step_handler(message, set_time)

def set_time(message):
    chat = message.chat.id
    now = datetime.datetime.now()
    choice = message.text

    if choice == "Через 5 минут":
        t = now + datetime.timedelta(minutes=5)
    elif choice == "Через 1 час":
        t = now + datetime.timedelta(hours=1)
    elif choice == "Сегодня позже":
        t = now.replace(hour=21, minute=0, second=0)
        if t < now:
            t += datetime.timedelta(days=1)
    elif choice == "Завтра утром":
        t = (now + datetime.timedelta(days=1)).replace(hour=9, minute=0, second=0)
    elif choice == "Выбрать вручную":
        bot.send_message(chat, "Введите время в формате: ГГГГ-ММ-ДД чч:мм:сс", reply_markup=types.ReplyKeyboardRemove())
        return bot.register_next_step_handler(message, set_time_manual)
    else:
        bot.send_message(chat, "Пожалуйста, выберите кнопку.")
        return bot.register_next_step_handler(message, set_time)

    user_temp[chat]["time"] = t
    choose_repeat(chat)

def set_time_manual(message):
    chat = message.chat.id
    try:
        t = datetime.datetime.strptime(message.text, "%Y-%m-%d %H:%M:%S")
        user_temp[chat]["time"] = t
    except ValueError:
        bot.send_message(chat, "Неверный формат. Пример: 2024-05-10 14:30:00")
        return bot.register_next_step_handler(message, set_time_manual)
    choose_repeat(chat)

# ======================================================
# ВЫБОР ПОВТОРЕНИЯ
# ======================================================
def choose_repeat(chat):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    markup.add("Один раз", "Каждый день", "Каждую неделю")
    bot.send_message(chat, "Выберите повтор задачи:", reply_markup=markup)
    bot.register_next_step_handler_by_chat_id(chat, finish_task)

# ======================================================
# СОЗДАНИЕ ЗАДАЧИ
# ======================================================
def finish_task(message):
    chat = message.chat.id
    repeat = message.text

    valid = ["Один раз", "Каждый день", "Каждую неделю"]
    if repeat not in valid:
        bot.send_message(chat, "Пожалуйста, выберите кнопку.")
        return bot.register_next_step_handler(message, finish_task)

    task = user_temp[chat]
    task["repeat"] = repeat

    if chat not in tasks:
        tasks[chat] = []

    timer = create_timer(chat, task)
    task["timer"] = timer
    tasks[chat].append(task)

    bot.send_message(
        chat,
        f"Задача создана!\n\n"
        f"📝 {task['name']}\n"
        f"Категория: {task['priority']}\n"
        f"Время: {task['time']}\n"
        f"Повтор: {task['repeat']}",
        reply_markup=types.ReplyKeyboardRemove()
    )

    del user_temp[chat]

# ======================================================
# ТАЙМЕР
# ======================================================
def create_timer(chat_id, task):
    now = datetime.datetime.now()
    delta = (task["time"] - now).total_seconds()
    if delta < 0:
        delta = 1
    t = threading.Timer(delta, trigger_task, [chat_id, task])
    t.start()
    return t

def trigger_task(chat_id, task):
    bot.send_message(
        chat_id,
        f"⏰ Напоминание!\n\n*{task['name']}*\n_Категория: {task['priority']}_",
        parse_mode="Markdown"
    )

    if task["repeat"] == "Каждый день":
        task["time"] += datetime.timedelta(days=1)
        task["timer"] = create_timer(chat_id, task)
    elif task["repeat"] == "Каждую неделю":
        task["time"] += datetime.timedelta(weeks=1)
        task["timer"] = create_timer(chat_id, task)

# ======================================================
# ПРОСМОТР ЗАДАЧ
# ======================================================
@bot.message_handler(commands=["tasks"])
def show_tasks(message):
    chat = message.chat.id
    if chat not in tasks or len(tasks[chat]) == 0:
        bot.send_message(chat, "У вас нет задач.")
        return

    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    for t in tasks[chat]:
        markup.add(t["name"])
    markup.add("Отмена")

    bot.send_message(chat, "Ваши задачи:", reply_markup=markup)
    bot.register_next_step_handler(message, task_options)

def task_options(message):
    chat = message.chat.id
    name = message.text
    if name == "Отмена":
        bot.send_message(chat, "Действие отменено.", reply_markup=types.ReplyKeyboardRemove())
        return
    # Можно добавить кнопки: удалить/редактировать
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    markup.add("Удалить", "Назад")
    user_temp[chat] = {"selected_task": name}
    bot.send_message(chat, f"Вы выбрали: {name}", reply_markup=markup)
    bot.register_next_step_handler(message, task_action)

def task_action(message):
    chat = message.chat.id
    action = message.text
    selected_task = user_temp[chat]["selected_task"]

    if action == "Удалить":
        for t in tasks[chat]:
            if t["name"] == selected_task:
                t["timer"].cancel()
                tasks[chat].remove(t)
                bot.send_message(chat, f"Задача '{selected_task}' удалена.", reply_markup=types.ReplyKeyboardRemove())
                return
        bot.send_message(chat, "Задача не найдена.", reply_markup=types.ReplyKeyboardRemove())
    elif action == "Назад":
        show_tasks(message)
    else:
        bot.send_message(chat, "Выберите кнопку.")

# ======================================================
# FALLBACK
# ======================================================
@bot.message_handler(func=lambda msg: True)
def fallback(message):
    bot.send_message(message.chat.id, "Чтобы создать задачу, напишите /reminder")

# ======================================================
# RUN
# ======================================================
bot.delete_webhook(drop_pending_updates=True)
bot.polling(none_stop=True)
