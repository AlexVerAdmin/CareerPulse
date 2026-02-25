import sqlite3
import os

db_path = "d:/ICH/CareerPulse/data/career_pulse.sqlite"
if not os.path.exists(db_path):
    print("DB FAIL: Not found.")
else:
    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT count(*) FROM vacancies")
        total = cursor.fetchone()[0]
        cursor.execute("SELECT status, count(*) FROM vacancies GROUP BY status")
        stats = dict(cursor.fetchall())
        cursor.execute("SELECT signature, title, company, status, is_active FROM vacancies")
        rows = cursor.fetchall()
        
    print(f"--- DATABASE DEBUG ---")
    print(f"Total Rows: {total}")
    print(f"By Status: {stats}")
    print(f"Last 5 entries:")
    for r in rows[-5:]:
        print(f"  {r}")
