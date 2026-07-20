# telethon_tracker.py
import asyncio
from datetime import datetime, timezone, timedelta
from telethon import TelegramClient
import database as db
from config import API_ID, API_HASH

MSK = timezone(timedelta(hours=3))

_client = None

async def get_async_client():
    global _client
    if _client is None:
        client = TelegramClient('session_name', API_ID, API_HASH)
        await client.start()
        print("✅ Успешный вход в аккаунт Telegram (через Telethon)!")
        _client = client
    return _client

def run_monitoring():
    print("🟢 Запущен мониторинг через Telethon...")
    
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    async def monitor_loop():
        client = await get_async_client()
        
        while True:
            import time
            all_data = db.get_all_tracked()
            if not all_data:
                time.sleep(5)
                continue

            # ======================================================
            # 1. ПОДТЯГИВАЕМ @username ДЛЯ ВСЕХ ВЛАДЕЛЬЦЕВ (ID в ключах)
            # ======================================================
            for owner_id_str in all_data.keys():
                try:
                    owner_id_int = int(owner_id_str)
                except ValueError:
                    continue

                # Проверяем в базе, есть ли у владельца @username.
                # Для этого мы смотрим логи чата (там есть поле "username").
                # Если в логах есть @username — мы его запоминаем.
                logs = db.get_chat_logs()
                found_username = None
                for log in logs:
                    if str(log["user_id"]) == owner_id_str:
                        found_username = log["username"]
                        if found_username and not found_username.startswith('@'):
                            found_username = f"@{found_username}"
                        break
                
                # Если не нашли в логах, пытаемся получить через Telethon (только 1 раз за цикл)
                if not found_username:
                    try:
                        entity = await client.get_entity(owner_id_int)
                        if entity.username:
                            found_username = f"@{entity.username}"
                    except:
                        pass

                # Если нашли @username для владельца, сохраняем его в ОТДЕЛЬНЫЙ файл!
                # (Мы не можем хранить его в tracked_users.json, потому что это список целей, а не владельцев).
                # Мы создадим для этого отдельный JSON.
                if found_username:
                    # Загружаем файл с именами владельцев
                    owner_names = db.load_json("owner_names.json", {})
                    if owner_names.get(owner_id_str) != found_username:
                        owner_names[owner_id_str] = found_username
                        db.save_json("owner_names.json", owner_names)
                        print(f"🔄 Подтянут @username для владельца {owner_id_str}: {found_username}")

            # ======================================================
            # 2. ОСНОВНАЯ ПРОВЕРКА ОТСЛЕЖИВАЕМЫХ ПОЛЬЗОВАТЕЛЕЙ
            # ======================================================
            for owner_id_str, targets in all_data.items():
                try:
                    owner_id = int(owner_id_str)
                except ValueError:
                    continue
                if not isinstance(targets, dict): continue

                for username_or_id, info in targets.items():
                    if not isinstance(info, dict) or not info.get("tracking", True):
                        continue
                    
                    try:
                        # Если в базе чистый ID — подтягиваем @username
                        if not username_or_id.startswith('@'):
                            try:
                                entity = await client.get_entity(int(username_or_id))
                                if entity.username:
                                    real_username = f"@{entity.username}"
                                    db_data = db.get_all_tracked()
                                    if str(owner_id) in db_data and username_or_id in db_data[str(owner_id)]:
                                        db_data[str(owner_id)][real_username] = db_data[str(owner_id)].pop(username_or_id)
                                        db_data[str(owner_id)][real_username]["user_id"] = entity.id
                                        db.save_json(db.TRACKED_FILE, db_data)
                                        print(f"🔄 Подтянут @username для {username_or_id}: {real_username}")
                                        username_or_id = real_username
                            except:
                                pass

                        # Если есть @username, но нет ID — подтягиваем ID
                        info = db.get_target_info(owner_id, username_or_id)
                        if username_or_id.startswith('@') and not info.get("user_id"):
                            try:
                                entity = await client.get_entity(username_or_id)
                                if entity.id:
                                    db.update_target_status(owner_id, username_or_id, {"user_id": entity.id})
                                    print(f"🆔 Подтянут ID для {username_or_id}: {entity.id}")
                            except:
                                pass

                        # Проверка статуса
                        if username_or_id.startswith('@'):
                            entity_to_check = username_or_id
                        else:
                            entity_to_check = int(username_or_id)
                        
                        entity = await client.get_entity(entity_to_check)
                        
                        is_online_now = False
                        if entity.status:
                            from telethon.tl.types import UserStatusOnline
                            is_online_now = isinstance(entity.status, UserStatusOnline)
                        
                        was_online = info.get("online", False)

                        if is_online_now and not was_online:
                            db.update_target_status(owner_id, username_or_id, {
                                "online": True,
                                "active_session_start": datetime.now(MSK).isoformat()
                            })
                            log_msg = f"🟢 {username_or_id} зашел в онлайн."
                            db.write_user_log(owner_id, username_or_id, log_msg)
                            print(log_msg)
                            if info.get("notify", False):
                                db.add_notification(owner_id, log_msg)

                        elif not is_online_now and was_online:
                            start_time = info.get("active_session_start")
                            db.update_target_status(owner_id, username_or_id, {
                                "online": False,
                                "active_session_start": None
                            })
                            
                            duration_str = "0:00:00"
                            if start_time:
                                start_dt = datetime.fromisoformat(start_time)
                                duration = (datetime.now(MSK) - start_dt).total_seconds()
                                duration_str = str(timedelta(seconds=int(duration)))
                                db.update_user_stats_total_time(owner_id, username_or_id, duration)

                            log_msg = f"🔴 {username_or_id} вышел.\n⏱ Длительность: {duration_str}"
                            db.write_user_log(owner_id, username_or_id, log_msg.replace("\n", " "))
                            print(log_msg)
                            if info.get("notify", False):
                                db.add_notification(owner_id, log_msg)

                    except Exception as e:
                        print(f"❌ Ошибка при проверке {username_or_id}: {e}")

            time.sleep(1)

    loop.run_until_complete(monitor_loop())