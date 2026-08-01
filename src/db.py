import sqlite3
from datetime import datetime
import os

DB_PATH = 'smartpass.db'

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS registered_vehicles (
            plate_number TEXT PRIMARY KEY,
            owner_name TEXT,
            department TEXT,
            access_status TEXT
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS access_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            plate_number TEXT,
            timestamp TEXT,
            status TEXT
        )
    ''')
    
    cursor.execute("SELECT COUNT(*) FROM registered_vehicles")
    if cursor.fetchone()[0] == 0:
        dummy_data = [
            ('GJ05AB1234', 'John Doe', 'Engineering', 'Authorized'),
            ('MH01CD5678', 'Jane Smith', 'HR', 'Authorized'),
            ('DL09XY9999', 'Unknown User', 'Unknown', 'Blacklisted')
        ]
        cursor.executemany("INSERT INTO registered_vehicles VALUES (?, ?, ?, ?)", dummy_data)
        
    conn.commit()
    conn.close()

def check_plate(plate_number):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT access_status, owner_name FROM registered_vehicles WHERE plate_number = ?", (plate_number,))
    result = cursor.fetchone()
    conn.close()
    
    if result:
        return result[0], result[1]
    return "Unknown", None

def log_entry(plate_number, status):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("INSERT INTO access_logs (plate_number, timestamp, status) VALUES (?, ?, ?)", 
                   (plate_number, timestamp, status))
    conn.commit()
    conn.close()
    return timestamp