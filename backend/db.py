#!/usr/bin/python3
# -*- coding: utf-8 -*-
import sqlite3
import os
import datetime
import config


# DB_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data.db')
DB_FILE = config.DB_FILE


def get_conn():
    # Ensure parent directory of DB file exists (helps when DB_FILE points to a project-relative data/)
    db_dir = os.path.dirname(DB_FILE)
    if db_dir:
        try:
            os.makedirs(db_dir, exist_ok=True)
        except Exception:
            # If we cannot create the directory, let sqlite raise a clearer error when trying to open
            pass

    conn = sqlite3.connect(DB_FILE, detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """初始化数据库并创建表"""
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute('''
        CREATE TABLE IF NOT EXISTS environment (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            time TEXT NOT NULL,
            temperature REAL,
            humidity REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        conn.commit()
    finally:
        conn.close()


def insert_record(time_str, temperature, humidity):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute('INSERT INTO environment (time, temperature, humidity) VALUES (?, ?, ?)',
                    (time_str, temperature, humidity))
        conn.commit()
    finally:
        conn.close()


def query_latest(limit=100):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute('SELECT time, temperature, humidity, created_at FROM environment ORDER BY id DESC LIMIT ?', (limit,))
        return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()
