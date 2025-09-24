import logging
import re
from datetime import datetime
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton, KeyboardButton
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)

import config
import database

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# --- Helper Functions ---

def get_program_text():
    """Reads the event program from the configured file."""
    try:
        with open(config.PROGRAM_FILE, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        logger.error(f"Program file not found at {config.PROGRAM_FILE}")
        return "Программа мероприятия временно недоступна."

def main_menu_keyboard():
    """Returns the main inline keyboard after initial registration."""
    keyboard = [
        [InlineKeyboardButton("Подтверждаю ознакомление", callback_data=config.CALLBACK_ACKNOWLEDGE)],
        [InlineKeyboardButton("Задать вопрос", callback_data=config.CALLBACK_ASK_QUESTION)],
        [InlineKeyboardButton("Получить ссылку на чат", callback_data=config.CALLBACK_GET_CHAT_LINK)],
    ]
    return InlineKeyboardMarkup(keyboard)

def registered_user_menu_keyboard():
    """Returns the menu for an already registered user."""
    keyboard = [
        [InlineKeyboardButton("Показать программу", callback_data=config.CALLBACK_SHOW_PROGRAM)],
        [InlineKeyboardButton("Изменить данные", callback_data=config.CALLBACK_CHANGE_DATA)],
        [InlineKeyboardButton("Задать вопрос", callback_data=config.CALLBACK_ASK_QUESTION)],
        [InlineKeyboardButton("Получить ссылку на чат", callback_data=config.CALLBACK_GET_CHAT_LINK)],
    ]
    return InlineKeyboardMarkup(keyboard)

async def notify_moderator(context: ContextTypes.DEFAULT_TYPE, user_data):
    """Sends a notification to the moderator about a new registration."""
    message = f"""
Новая регистрация:

Имя: {user_data.get('first_name')}
Фамилия: {user_data.get('last_name')}
Телефон: {user_data.get('phone')}

Telegram: @{user_data.get('username', 'нет')}
User ID: {user_data.get('id')}
Время: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} (UTC)

Статус: зарегистрирован
"""
    try:
        await context.bot.send_message(chat_id=config.MODERATOR_ID, text=message)
        database.log_action(user_data.get('id'), "MODERATOR_NOTIFIED_SUCCESS")
    except Exception as e:
        logger.error(f"Failed to send message to moderator {config.MODERATOR_ID}: {e}")
        database.log_action(user_data.get('id'), "MODERATOR_NOTIFIED_FAILURE", payload={"error": str(e)})

# --- Command Handlers ---

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Displays a help message."""
    await update.message.reply_text(
        "Я помогу зарегистрироваться, выдать программу и нужные контакты.\n"
        "Доступные команды:\n"
        "/start - Начать или перезапустить\n"
        "/menu - Показать основное меню\n"
        "/help - Показать эту справку\n"
        "/erase - Удалить ваши данные"
    )

async def menu_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Displays the main menu for registered users."""
    user = update.effective_user
    db_user = database.get_user(user.id)
    if db_user:
        await update.message.reply_text("Что хотите сделать?", reply_markup=registered_user_menu_keyboard())
    else:
        await update.message.reply_text("Вы еще не зарегистрированы. Пожалуйста, начните с команды /start.")

async def erase_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Deletes user data."""
    user_id = update.effective_user.id
    database.delete_user(user_id)
    await update.message.reply_text(
        "Ваши данные были удалены. Если вы передумаете, просто отправьте /start снова."
    )
    logger.info(f"User {user_id} has erased their data.")

# --- Conversation Handlers ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Entry point. Checks user status and starts registration if needed."""
    user = update.effective_user
    db_user = database.get_user(user.id)

    if db_user and db_user['first_name_input'] and db_user['last_name_input'] and db_user['phone']:
        status = "Вы уже зарегистрированы."
        if db_user['acknowledged']:
            status += " Вы подтвердили ознакомление с программой."
        else:
            status += " Вы еще не подтвердили ознакомление с программой."

        await update.message.reply_text(
            f"Привет, {db_user['first_name_input']}! {status}",
            reply_markup=registered_user_menu_keyboard()
        )
        return ConversationHandler.END

    context.user_data.clear()
    await update.message.reply_text(
        "Привет! Я бот мероприятия. Давайте познакомимся.\n"
        "Пожалуйста, укажите ваше имя.\n\n"
        "Отправьте /cancel, чтобы отменить регистрацию.\n\n"
        "Передавая данные, вы соглашаетесь на их обработку для целей регистрации и связи по мероприятию. "
        "Храним до конца мероприятия + 30 дней. Команда /erase — удаление ваших данных."
    )
    return config.ASK_FIRST_NAME

async def change_data_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Starts the process of changing user data."""
    context.user_data.clear()
    await update.callback_query.answer()
    await update.callback_query.message.reply_text(
        "Давайте обновим ваши данные. Пожалуйста, укажите ваше новое имя.\n\n"
        "Отправьте /cancel, чтобы отменить."
    )
    return config.ASK_FIRST_NAME

async def ask_last_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data['first_name'] = update.message.text
    await update.message.reply_text("Отлично! Теперь укажите вашу фамилию.")
    return config.ASK_LAST_NAME

async def ask_phone(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data['last_name'] = update.message.text
    reply_keyboard = [[KeyboardButton("Поделиться контактом", request_contact=True)]]
    await update.message.reply_text(
        "Спасибо. Теперь, пожалуйста, поделитесь вашим номером телефона или введите его вручную.",
        reply_markup=ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=True, resize_keyboard=True)
    )
    return config.ASK_PHONE

async def handle_phone(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user = update.effective_user
    phone_number = ""

    if update.message.contact:
        phone_number = update.message.contact.phone_number
    else:
        phone_regex = r"^\+?[0-9]{10,15}$"
        if re.match(phone_regex, update.message.text):
            phone_number = update.message.text
        else:
            await update.message.reply_text("Неверный формат телефона. Попробуйте еще раз.")
            return config.ASK_PHONE

    context.user_data.update({
        'phone': phone_number,
        'id': user.id,
        'username': user.username
    })

    database.create_or_update_user(
        tg_user_id=user.id,
        tg_username=user.username,
        first_name=context.user_data['first_name'],
        last_name=context.user_data['last_name'],
        phone=phone_number
    )

    await update.message.reply_text(
        "Спасибо! Ваши данные обновлены. Вот программа мероприятия:",
        reply_markup=ReplyKeyboardRemove(),
    )

    program_text = get_program_text()
    await update.message.reply_text(program_text, reply_markup=main_menu_keyboard())

    await notify_moderator(context, context.user_data)
    context.user_data.clear()
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Действие отменено.", reply_markup=ReplyKeyboardRemove())
    context.user_data.clear()
    return ConversationHandler.END

# --- Callback Query Handlers ---

async def acknowledge_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    database.set_acknowledged(user_id)
    await update.callback_query.answer()
    await update.callback_query.message.reply_text("Отлично! Зафиксировал, что вы ознакомились с программой.")
    database.log_action(user_id, config.CALLBACK_ACKNOWLEDGE)

async def ask_question_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles the 'Ask Question' button click."""
    await update.callback_query.answer()
    await update.callback_query.message.reply_text(
        f"Если остались вопросы — пишите модератору: {config.MODERATOR_USERNAME}"
    )
    database.log_action(update.effective_user.id, config.CALLBACK_ASK_QUESTION)

async def get_chat_link_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()
    await update.callback_query.message.reply_text(f"Вот ссылка на чат участников: {config.CHAT_LINK}")
    database.log_action(update.effective_user.id, config.CALLBACK_GET_CHAT_LINK)

async def show_program_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()
    program_text = get_program_text()
    await update.callback_query.message.reply_text(program_text, reply_markup=main_menu_keyboard())
    database.log_action(update.effective_user.id, config.CALLBACK_SHOW_PROGRAM)

def main() -> None:
    """Run the bot."""
    database.init_db()
    application = Application.builder().token(config.TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler("start", start),
            CallbackQueryHandler(change_data_start, pattern=f"^{config.CALLBACK_CHANGE_DATA}$")
        ],
        states={
            config.ASK_FIRST_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_last_name)],
            config.ASK_LAST_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_phone)],
            config.ASK_PHONE: [MessageHandler(filters.CONTACT | (filters.TEXT & ~filters.COMMAND), handle_phone)],
            config.MAIN_MENU: [],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    application.add_handler(conv_handler)

    # Add command handlers
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("menu", menu_command))
    application.add_handler(CommandHandler("erase", erase_command))

    # Add callback query handlers
    application.add_handler(CallbackQueryHandler(acknowledge_callback, pattern=f"^{config.CALLBACK_ACKNOWLEDGE}$"))
    application.add_handler(CallbackQueryHandler(ask_question_callback, pattern=f"^{config.CALLBACK_ASK_QUESTION}$"))
    application.add_handler(CallbackQueryHandler(get_chat_link_callback, pattern=f"^{config.CALLBACK_GET_CHAT_LINK}$"))
    application.add_handler(CallbackQueryHandler(show_program_callback, pattern=f"^{config.CALLBACK_SHOW_PROGRAM}$"))

    application.run_polling()

if __name__ == "__main__":
    main()
