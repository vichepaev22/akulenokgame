import sqlite3
import json
from datetime import datetime
import config

def init_db():
    """Initializes the database and creates tables if they don't exist."""
    conn = sqlite3.connect(config.DB_NAME)
    cursor = conn.cursor()

    # Create users table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tg_user_id BIGINT UNIQUE NOT NULL,
        tg_username TEXT,
        first_name_input TEXT,
        last_name_input TEXT,
        phone TEXT,
        acknowledged BOOLEAN DEFAULT FALSE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP,
        consent_gdpr BOOLEAN DEFAULT TRUE,
        erased_at TIMESTAMP
    )
    """)

    # Create audit_log table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tg_user_id BIGINT,
        action TEXT NOT NULL,
        payload TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()
    conn.close()

def get_user(tg_user_id):
    """Fetches a user by their Telegram user ID."""
    conn = sqlite3.connect(config.DB_NAME)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE tg_user_id = ? AND erased_at IS NULL", (tg_user_id,))
    user = cursor.fetchone()
    conn.close()
    return user

def create_or_update_user(tg_user_id, tg_username=None, first_name=None, last_name=None, phone=None):
    """Creates a new user or updates an existing one."""
    conn = sqlite3.connect(config.DB_NAME)
    cursor = conn.cursor()

    now = datetime.utcnow()

    cursor.execute("SELECT id FROM users WHERE tg_user_id = ?", (tg_user_id,))
    user_exists = cursor.fetchone()

    if user_exists:
        # Update existing user
        query = "UPDATE users SET updated_at = ?"
        params = [now]
        if tg_username:
            query += ", tg_username = ?"
            params.append(tg_username)
        if first_name:
            query += ", first_name_input = ?"
            params.append(first_name)
        if last_name:
            query += ", last_name_input = ?"
            params.append(last_name)
        if phone:
            query += ", phone = ?"
            params.append(phone)

        query += " WHERE tg_user_id = ?"
        params.append(tg_user_id)

        cursor.execute(query, tuple(params))
        log_action(tg_user_id, "UPDATED_USER_DATA")
    else:
        # Insert new user
        cursor.execute("""
        INSERT INTO users (tg_user_id, tg_username, first_name_input, last_name_input, phone, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (tg_user_id, tg_username, first_name, last_name, phone, now, now))
        log_action(tg_user_id, "REGISTERED")

    conn.commit()
    conn.close()

def set_acknowledged(tg_user_id):
    """Sets the acknowledged flag for a user to True."""
    conn = sqlite3.connect(config.DB_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET acknowledged = TRUE, updated_at = ? WHERE tg_user_id = ?", (datetime.utcnow(), tg_user_id))
    conn.commit()
    conn.close()
    log_action(tg_user_id, "ACKNOWLEDGED")

def delete_user(tg_user_id):
    """Marks a user as erased."""
    conn = sqlite3.connect(config.DB_NAME)
    cursor = conn.cursor()
    now = datetime.utcnow()
    cursor.execute("UPDATE users SET erased_at = ?, phone = NULL, first_name_input = NULL, last_name_input = NULL, tg_username = NULL WHERE tg_user_id = ?", (now, tg_user_id))
    conn.commit()
    conn.close()
    log_action(tg_user_id, "ERASED_DATA")

def log_action(tg_user_id, action, payload=None):
    """Logs an action to the audit_log table."""
    conn = sqlite3.connect(config.DB_NAME)
    cursor = conn.cursor()
    payload_json = json.dumps(payload) if payload else None
    cursor.execute("""
    INSERT INTO audit_log (tg_user_id, action, payload, created_at)
    VALUES (?, ?, ?, ?)
    """, (tg_user_id, action, payload_json, datetime.utcnow()))
    conn.commit()
    conn.close()
