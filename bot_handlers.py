# bot_handlers.py
from datetime import datetime, timezone, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import CommandHandler, CallbackQueryHandler, ContextTypes
import database as db
from config import SUPER_ADMIN_ID

MSK = timezone(timedelta(hours=3))

def get_main_menu(user_id):
    keyboard = [
        [InlineKeyboardButton("📋 Мои отслеживаемые", callback_data='menu_list')],
        [InlineKeyboardButton("📊 Мои логи", callback_data='menu_logs')],
        [InlineKeyboardButton("⚙️ Управление", callback_data='menu_control')],
        [InlineKeyboardButton("➕ Добавить", callback_data='menu_add')]
    ]
    if db.is_admin(user_id):
        keyboard.append([InlineKeyboardButton("🛡 Админ-панель", callback_data='menu_admin')])
    return InlineKeyboardMarkup(keyboard)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = f"🤖 <b>Статус-бот</b>\n\nВаш ID: <code>{user_id}</code>\n\n✅ Уведомления будут приходить сюда!"
    await update.message.reply_text(text, reply_markup=get_main_menu(user_id), parse_mode='HTML')

async def update_or_send(query, text, reply_markup=None):
    try:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode='HTML')
    except:
        await query.message.delete()
        await query.message.reply_text(text, reply_markup=reply_markup, parse_mode='HTML')

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = update.effective_user.id

    if data == 'main_menu':
        await update_or_send(query, "Главное меню:", reply_markup=get_main_menu(user_id))
        return

    if data == 'menu_add':
        await update_or_send(query, "✏️ Отправьте юзернейм или ID в формате:\n<code>/add @username</code> или <code>/add 123456789</code>")
        return

    if data == 'menu_list':
        targets = db.get_user_targets(user_id)
        if not targets:
            await update_or_send(query, "📭 Вы никого не отслеживаете.", reply_markup=get_main_menu(user_id))
            return
        msg = "📋 <b>Ваши отслеживаемые:</b>\n"
        for user, info in targets.items():
            status_icon = "🟢" if info.get("online") else "🔴"
            tracking_icon = "✅" if info.get("tracking", True) else "❌"
            
            display_name = user
            if info.get("user_id"):
                display_name = f"{user} (id {info['user_id']})"
            
            msg += f"- {display_name} {tracking_icon} ({status_icon} {'Онлайн' if info.get('online') else 'Офлайн'})\n"
        await update_or_send(query, msg, reply_markup=get_main_menu(user_id))

    if data == 'menu_logs':
        targets = db.get_user_targets(user_id)
        if not targets:
            await update_or_send(query, "📭 Список пуст.", reply_markup=get_main_menu(user_id))
            return
        keyboard = []
        for user, info in targets.items():
            display_name = user
            if info.get("user_id"):
                display_name = f"{user} (id {info['user_id']})"
            keyboard.append([InlineKeyboardButton(display_name, callback_data=f"user_logs|{user}")])
        keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data='main_menu')])
        await update_or_send(query, "📊 Выберите:", reply_markup=InlineKeyboardMarkup(keyboard))

    if data.startswith("user_logs|"):
        username = data.split("|")[1]
        stats = db.get_user_stats(user_id, username)
        if not stats or not stats.get("logs"):
            text = f"📭 У {username} нет записей."
        else:
            logs = stats["logs"][-40:]
            info = db.get_target_info(user_id, username)
            display_name = username
            if info.get("user_id"):
                display_name = f"{username} (id {info['user_id']})"
                
            text = f"📊 <b>Статистика {display_name}:</b>\n"
            text += f"⏱️ Всего: {str(timedelta(seconds=stats.get('total_time', 0)))}\n"
            text += f"📈 Сессий: {stats.get('sessions', 0)}\n\n<b>Последние 40:</b>\n" + "\n".join(logs)
        await update_or_send(query, text, reply_markup=get_main_menu(user_id))

    if data == 'menu_control':
        targets = db.get_user_targets(user_id)
        if not targets:
            await update_or_send(query, "❌ Список пуст.", reply_markup=get_main_menu(user_id))
            return
        keyboard = []
        for user, info in targets.items():
            t_status = "🟢 Вкл" if info.get("tracking", True) else "🔴 Выкл"
            n_status = "🔔 Вкл" if info.get("notify", False) else "🔕 Выкл"
            display_name = user
            if info.get("user_id"):
                display_name = f"{user} (id {info['user_id']})"
            keyboard.append([InlineKeyboardButton(f"{display_name} [T:{t_status} | N:{n_status}]", callback_data=f"ctrl|{user}")])
        keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data='main_menu')])
        await update_or_send(query, "⚙️ Управление:", reply_markup=InlineKeyboardMarkup(keyboard))

    if data.startswith("ctrl|"):
        username = data.split("|")[1]
        info = db.get_target_info(user_id, username)
        display_name = username
        if info.get("user_id"):
            display_name = f"{username} (id {info['user_id']})"
            
        keyboard = [
            [InlineKeyboardButton("🟢 Вкл отслеж.", callback_data=f"toggle_track|{username}|1")],
            [InlineKeyboardButton("🔴 Выкл отслеж.", callback_data=f"toggle_track|{username}|0")],
            [InlineKeyboardButton("🔔 Вкл уведом.", callback_data=f"toggle_notify|{username}|1")],
            [InlineKeyboardButton("🔕 Выкл уведом.", callback_data=f"toggle_notify|{username}|0")],
            [InlineKeyboardButton("🗑️ Удалить", callback_data=f"remove_user|{username}")],
            [InlineKeyboardButton("🔙 Назад", callback_data='menu_control')]
        ]
        await update_or_send(query, f"⚙️ {display_name}:\nОтслеж.: {'🟢 Вкл' if info.get('tracking', True) else '🔴 Выкл'}\nУведом.: {'🔔 Вкл' if info.get('notify', False) else '🔕 Выкл'}", reply_markup=InlineKeyboardMarkup(keyboard))

    if data.startswith("toggle_track|"):
        parts = data.split("|")
        username, toggle = parts[1], parts[2] == "1"
        if db.update_target_status(user_id, username, {"tracking": toggle}):
            await update_or_send(query, f"✅ {username} отслеж. {'включено' if toggle else 'выключено'}!", reply_markup=get_main_menu(user_id))

    if data.startswith("toggle_notify|"):
        parts = data.split("|")
        username, toggle = parts[1], parts[2] == "1"
        if db.update_target_status(user_id, username, {"notify": toggle}):
            await update_or_send(query, f"✅ Для {username} уведом. {'включены' if toggle else 'выключены'}!", reply_markup=get_main_menu(user_id))

    if data.startswith("remove_user|"):
        username = data.split("|")[1]
        if db.remove_target_from_user(user_id, username):
            await update_or_send(query, f"✅ {username} удален из списка!", reply_markup=get_main_menu(user_id))
        else:
            await update_or_send(query, "❌ Ошибка удаления.", reply_markup=get_main_menu(user_id))

    # ===================== АДМИНКА =====================
    if data == 'menu_admin':
        if not db.is_admin(user_id):
            return
        keyboard = [
            [InlineKeyboardButton("👥 Список всех пользователей", callback_data='admin_list_users')],
            [InlineKeyboardButton("📜 Логи чата", callback_data='admin_chat_logs')],
            [InlineKeyboardButton("➕ Добавить админа", callback_data='admin_add_admin')],
            [InlineKeyboardButton("➖ Удалить админа", callback_data='admin_remove_admin')],
            [InlineKeyboardButton("🔙 Назад", callback_data='main_menu')]
        ]
        await update_or_send(query, "🛡 Панель Супер-Админа:", reply_markup=InlineKeyboardMarkup(keyboard))

    if data == 'admin_list_users':
        all_tracked = db.get_all_tracked()
        if not all_tracked:
            await update_or_send(query, "📭 Пусто.", reply_markup=get_back_button('menu_admin'))
            return
        
        # ЗАГРУЖАЕМ ИМЕНА ВЛАДЕЛЬЦЕВ ИЗ ФАЙЛА owner_names.json (подтягивается трекером)
        owner_names = db.load_json("owner_names.json", {})
        
        keyboard = []
        for owner_id_str in all_tracked.keys():
            try:
                int(owner_id_str)
                username_display = owner_names.get(owner_id_str)
                
                if username_display:
                    label = f"{username_display} (ID: {owner_id_str})"
                else:
                    label = f"ID: {owner_id_str}"
                
                keyboard.append([InlineKeyboardButton(label, callback_data=f"admin_view_user|{owner_id_str}")])
            except ValueError:
                continue
                
        keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data='menu_admin')])
        await update_or_send(query, "👥 Выберите пользователя для просмотра:", reply_markup=InlineKeyboardMarkup(keyboard))

    if data.startswith("admin_view_user|"):
        target_id = data.split("|")[1]
        targets = db.get_user_targets(int(target_id))
        
        all_logs = db.get_chat_logs()
        username_found = "Неизвестно"
        for log in reversed(all_logs):
            if log["user_id"] == target_id:
                username_found = log["username"]
                break
        
        if not targets:
            text = f"👤 <b>Пользователь ID {target_id}</b>\n@{username_found}\n📭 Никого не отслеживает."
        else:
            text = f"👤 <b>Пользователь ID {target_id}</b>\n@{username_found}\n<b>Отслеживаемые:</b>\n"
            for user, info in targets.items():
                tracking = "✅" if info.get("tracking", True) else "❌"
                notify = "🔔" if info.get("notify", False) else "🔕"
                
                display_name = user
                if info.get("user_id"):
                    display_name = f"{user} (id {info['user_id']})"
                    
                text += f"- {display_name} (Отслеж: {tracking}, Уведом: {notify})\n"
        await update_or_send(query, text, reply_markup=get_back_button('menu_admin'))

    if data == 'admin_chat_logs':
        logs = db.get_chat_logs()
        if not logs:
            await update_or_send(query, "📭 Логов чата пока нет.", reply_markup=get_back_button('menu_admin'))
            return
        
        text = "📜 <b>Последние логи чата:</b>\n"
        for log in logs[-20:]:
            text += f"<code>[{log['timestamp']}]</code> {log['username']} ({log['user_id']}): {log['text']}\n"
        await update_or_send(query, text, reply_markup=get_back_button('menu_admin'))

    if data == 'admin_add_admin':
        await update_or_send(query, "✏️ Отправьте ID:\n<code>/add_admin 123456789</code>")

    if data == 'admin_remove_admin':
        admins = db.load_json(db.ADMINS_FILE, [])
        if len(admins) <= 1:
            await update_or_send(query, "❌ Нельзя удалить последнего.", reply_markup=get_back_button('menu_admin'))
            return
        keyboard = []
        for a_id in admins:
            if a_id != SUPER_ADMIN_ID:
                keyboard.append([InlineKeyboardButton(f"Удалить {a_id}", callback_data=f"del_admin|{a_id}")])
        keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data='menu_admin')])
        await update_or_send(query, "Выберите админа для удаления:", reply_markup=InlineKeyboardMarkup(keyboard))

    if data.startswith("del_admin|"):
        target_id = int(data.split("|")[1])
        if db.remove_admin(user_id, target_id):
            await update_or_send(query, f"✅ Админ {target_id} понижен!", reply_markup=get_back_button('menu_admin'))
        else:
            await update_or_send(query, "❌ Ошибка удаления.", reply_markup=get_back_button('menu_admin'))

def get_back_button(callback):
    return InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data=callback)]])

async def add_user_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not context.args:
        await update.message.reply_text("❌ Пример: <code>/add @username</code> или <code>/add 123456789</code>")
        return
    identifier = context.args[0].strip()
    
    if db.add_target_to_user(user_id, identifier, None):
        await update.message.reply_text(f"✅ {identifier} добавлен в список! (ID подгрузится автоматически)", reply_markup=get_main_menu(user_id))
    else:
        await update.message.reply_text(f"ℹ️ {identifier} уже отслеживается.", reply_markup=get_main_menu(user_id))

async def add_admin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != SUPER_ADMIN_ID: return
    if not context.args:
        await update.message.reply_text("❌ <code>/add_admin 123456789</code>")
        return
    target_id = int(context.args[0])
    if db.add_new_admin(update.effective_user.id, target_id):
        await update.message.reply_text(f"✅ Админ {target_id} повышен!")
    else:
        await update.message.reply_text("❌ Ошибка: проверьте ID или он уже админ.")