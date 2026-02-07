import sqlite3
import os

db_path = "leaf_check.db"
if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("ALTER TABLE reports ADD COLUMN yolo_time FLOAT;")
        print("Added yolo_time column")
    except Exception as e:
        print(f"yolo_time error: {e}")
        
    try:
        cursor.execute("ALTER TABLE reports ADD COLUMN total_time FLOAT;")
        print("Added total_time column")
    except Exception as e:
        print(f"total_time error: {e}")
        
    conn.commit()
    conn.close()
else:
    print("Database not found")
