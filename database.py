# database.py
import os
import json
from config import SUPER_ADMIN_ID

TRACKED_FILE = "tracked_users.json"
STATS_FILE = "stats.json"
ADMINS_FILE = "admins.json"
QUEUE_FILE = "notification_queue.json"
CHAT_LOGS_FILE = "chat_logs.json"

def load_json(file, default=None):
    if default is None: 
        default = {}
    if os.path.exists(file):
        with open(file, "r", encoding="utf-8") as f:
            return json.load(f)
    return default

def save_json(file, data):
    with open(file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

if not os.path.exists(ADMINS_FILE):
    save_json(ADMINS_FILE, [SUPER_ADMIN_ID])

if not os.path.exists(QUEUE_FILE):
    save_json(QUEUE_FILE, [])

if not os.path.exists(CHAT_LOGS_FILE):
    save_json(CHAT_LOGS_FILE, [])

def save_chat_log(user_id, username, text):
    from datetime import datetime, timezone, timedelta
    MSK = timezone(timedelta(hours=3))
    timestamp = datetime.now(MSK).strftime("%Y-%m-%d %H:%M:%S")
    
    logs = load_json(CHAT_LOGS_FILE, [])
    logs.append({
        "user_id": str(user_id),
        "username": username,
        "text": text,
        "timestamp": timestamp
    })
    if len(logs) > 200:
        logs = logs[-200:]
    save_json(CHAT_LOGS_FILE, logs)

def get_chat_logs():
    return load_json(CHAT_LOGS_FILE, [])

def add_notification(chat_id, text):
    queue = load_json(QUEUE_FILE, [])
    queue.append({"chat_id": chat_id, "text": text})
    save_json(QUEUE_FILE, queue)

def get_and_clear_notifications():
    queue = load_json(QUEUE_FILE, [])
    save_json(QUEUE_FILE, [])
    return queue

def get_user_targets(user_id):
    db = load_json(TRACKED_FILE)
    return db.get(str(user_id), {})

def add_target_to_user(user_id, target_username, target_id=None):
    db = load_json(TRACKED_FILE)
    if str(user_id) not in db: 
        db[str(user_id)] = {}
    if target_username in db[str(user_id)]: 
        return False
    
    db[str(user_id)][target_username] = {
        "online": False, 
        "tracking": True, 
        "notify": False, 
        "active_session_start": None,
        "user_id": target_id
    }
    save_json(TRACKED_FILE, db)
    return True

def remove_target_from_user(user_id, target_username):
    db = load_json(TRACKED_FILE)
    if str(user_id) in db and target_username in db[str(user_id)]:
        del db[str(user_id)][target_username]
        save_json(TRACKED_FILE, db)
        return True
    return False

def update_target_status(user_id, target_username, updates):
    db = load_json(TRACKED_FILE)
    if str(user_id) in db and target_username in db[str(user_id)]:
        db[str(user_id)][target_username].update(updates)
        save_json(TRACKED_FILE, db)
        return True
    return False

def get_target_info(user_id, target_username):
    db = load_json(TRACKED_FILE)
    return db.get(str(user_id), {}).get(target_username, {})

def get_all_tracked():
    return load_json(TRACKED_FILE)

def write_user_log(owner_id, username, msg):
    from datetime import datetime, timezone, timedelta
    MSK = timezone(timedelta(hours=3))
    timestamp = datetime.now(MSK).strftime("%Y-%m-%d %H:%M:%S")
    
    stats = load_json(STATS_FILE)
    if str(owner_id) not in stats: 
        stats[str(owner_id)] = {}
    if username not in stats[str(owner_id)]:
        stats[str(owner_id)][username] = {"logs": [], "total_time": 0, "sessions": 0}
    
    stats[str(owner_id)][username]["logs"].append(f"[{timestamp}] {msg}")
    save_json(STATS_FILE, stats)

def get_user_stats(owner_id, username):
    stats = load_json(STATS_FILE)
    return stats.get(str(owner_id), {}).get(username, {})

def update_user_stats_total_time(owner_id, username, duration):
    stats = load_json(STATS_FILE)
    if str(owner_id) not in stats: 
        stats[str(owner_id)] = {}
    if username not in stats[str(owner_id)]:
        stats[str(owner_id)][username] = {"logs": [], "total_time": 0, "sessions": 0}
    stats[str(owner_id)][username]["total_time"] += int(duration)
    stats[str(owner_id)][username]["sessions"] += 1
    save_json(STATS_FILE, stats)

def is_admin(user_id):
    admins = load_json(ADMINS_FILE, [])
    return user_id in admins

def add_new_admin(user_id, new_admin_id):
    if user_id != SUPER_ADMIN_ID: 
        return False
    admins = load_json(ADMINS_FILE, [])
    if new_admin_id in admins: 
        return False
    admins.append(new_admin_id)
    save_json(ADMINS_FILE, admins)
    return True

def remove_admin(user_id, target_admin_id):
    if user_id != SUPER_ADMIN_ID: 
        return False
    admins = load_json(ADMINS_FILE, [])
    if target_admin_id not in admins: 
        return False
    if target_admin_id == SUPER_ADMIN_ID: 
        return False
    admins.remove(target_admin_id)
    save_json(ADMINS_FILE, admins)
    return True