import os
import sqlite3
from main import app

with app.app_context():
    print('db exists', os.path.exists('app.db'))
    conn = sqlite3.connect('app.db')
    print(conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall())
    conn.close()
