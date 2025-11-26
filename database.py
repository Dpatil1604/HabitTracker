import sqlite3

def create_db():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    # Users table
    c.execute('''
        CREATE TABLE IF NOT EXISTS users(
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT UNIQUE,
            password TEXT
        )
    ''')

    # Habits table
    c.execute('''
        CREATE TABLE IF NOT EXISTS habits(
            habit_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            habit_name TEXT,
            created_at DATE,
            FOREIGN KEY(user_id) REFERENCES users(user_id)
        )
    ''')

    # Habit Status table
    c.execute('''
        CREATE TABLE IF NOT EXISTS habit_status(
            status_id INTEGER PRIMARY KEY AUTOINCREMENT,
            habit_id INTEGER,
            date DATE,
            completed INTEGER,
            FOREIGN KEY(habit_id) REFERENCES habits(habit_id)
        )
    ''')

    # Tasks table
    c.execute('''
        CREATE TABLE IF NOT EXISTS tasks(
            task_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            task_title TEXT,
            is_done INTEGER,
            created_at DATE,
            FOREIGN KEY(user_id) REFERENCES users(user_id)
        )
    ''')

    conn.commit()
    conn.close()
    print("Database & tables created successfully.")

# ================================
# ⭐ ADD THIS FUNCTION (IMPORTANT)
# ================================
def get_db_connection():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn


create_db()
