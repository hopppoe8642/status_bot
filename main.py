# main.py
import threading
from telegram import Update
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
from telegram.request import HTTPXRequest
import config
import bot_handlers
import telethon_tracker
import database as db

# ID для гарантированной отправки (ваш ID)
ADMIN_CHAT_ID = config.SUPER_ADMIN_ID

async def log_chat_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message and update.message.text:
        user_id = update.effective_user.id
        username = update.effective_user.full_name
        text = update.message.text
        db.save_chat_log(user_id, username, text)

async def send_notification_callback(context):
    try:
        notifications = db.get_and_clear_notifications()
        if notifications:
            for note in notifications:
                try:
                    # ВАЖНО: Отправляем уведомление по chat_id из очереди
                    await context.bot.send_message(
                        chat_id=note["chat_id"],
                        text=note["text"]
                    )
                    print(f"📨 Отправлено уведомление в чат {note['chat_id']}")
                except Exception as e:
                    print(f"❌ Ошибка отправки в чат {note['chat_id']}: {e}")
                    
                    # ЕСЛИ ОШИБКА: пробуем отправить прямо в ваш ADMIN_CHAT_ID
                    try:
                        await context.bot.send_message(
                            chat_id=ADMIN_CHAT_ID,
                            text=f"⚠️ Уведомление не доставлено в {note['chat_id']}!\n\n{note['text']}"
                        )
                        print(f"📨 Отправлено резервное уведомление в {ADMIN_CHAT_ID}")
                    except Exception as e2:
                        print(f"❌ Критическая ошибка: {e2}")
    except Exception as e:
        print(f"❌ Ошибка в JobQueue: {e}")

def main():
    req = HTTPXRequest(connect_timeout=30.0, proxy=config.PROXY_URL if config.PROXY_URL else None)
    
    app = Application.builder().token(config.BOT_TOKEN).request(req).build()

    app.add_handler(CommandHandler("start", bot_handlers.start))
    app.add_handler(CommandHandler("add", bot_handlers.add_user_cmd))
    app.add_handler(CommandHandler("add_admin", bot_handlers.add_admin_cmd))
    app.add_handler(CallbackQueryHandler(bot_handlers.button_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, log_chat_messages))

    app.job_queue.run_repeating(send_notification_callback, interval=2, first=0)

    threading.Thread(target=telethon_tracker.run_monitoring, daemon=True).start()

    print("✅ Бот и Telethon трекер запущены!")
    
    app.run_polling()

if __name__ == "__main__":
    main()