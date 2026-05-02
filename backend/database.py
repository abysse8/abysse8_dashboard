import sqlite3
import os

DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data', 'soil_monitor.db'))

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_db()
    conn.execute('DROP TABLE IF EXISTS soil_readings')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS soil_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT,
            bed_id TEXT,
            channel INTEGER,
            moisture_raw INTEGER,
            received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS devices (
            device_id TEXT PRIMARY KEY,
            last_seen TIMESTAMP,
            status TEXT
        )
    ''')
    conn.commit()
    conn.close()

def clear_db():
    conn = get_db()
    conn.execute('DELETE FROM soil_readings')
    conn.execute('DELETE FROM devices')
    conn.commit()
    conn.close()
    print("Database cleared.")

def save_reading(device_id, bed_id, channel, moisture_raw):
    conn = get_db()
    conn.execute('''
        INSERT INTO soil_readings (device_id, bed_id, channel, moisture_raw)
        VALUES (?, ?, ?, ?)
    ''', (device_id, bed_id, channel, moisture_raw))
    conn.execute('''
        INSERT INTO devices (device_id, last_seen, status)
        VALUES (?, CURRENT_TIMESTAMP, 'online')
        ON CONFLICT(device_id) DO UPDATE SET last_seen=CURRENT_TIMESTAMP, status='online'
    ''', (device_id,))
    conn.commit()
    conn.close()

def update_device_status(device_id, status):
    conn = get_db()
    conn.execute('''
        INSERT INTO devices (device_id, last_seen, status)
        VALUES (?, CURRENT_TIMESTAMP, ?)
        ON CONFLICT(device_id) DO UPDATE SET last_seen=CURRENT_TIMESTAMP, status=?
    ''', (device_id, status, status))
    conn.commit()
    conn.close()
